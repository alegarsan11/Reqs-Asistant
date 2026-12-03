"""Standard Assistant: answers DO-178C questions offline, from excerpts given to the model."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine
from reqs_asistant.errors import ReqsAsistantError

SUMMARY_PATH = Path(__file__).resolve().parent.parent / "knowledge" / "do178c.md"
SUMMARY_SECTIONS = 4
LOCAL_FRAGMENTS = 3
FRAGMENT_CHARS = 1500

_WORD = re.compile(r"\d+(?:\.\d+)+|[a-z0-9]{2,}")
_STOPWORDS = frozenset(
    "al como con cual cuales de del do el en es la las lo los me para por que se si sobre son "
    "su un una norma 178c an and are for in is of on the to what which how".split()
)


@dataclass(frozen=True)
class Passage:
    title: str
    text: str


@dataclass(frozen=True)
class StandardAnswer:
    answer: str
    sources: tuple[str, ...]
    uses_local_copy: bool


def _terms(text: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    words = (word for word in _WORD.findall(plain) if word not in _STOPWORDS)
    # Words are cut to a common stem; section numbers are kept whole.
    return {word if "." in word else word[:6] for word in words}


def _rank(passages: list[Passage], query: set[str], limit: int) -> list[Passage]:
    indexed = [(passage, _terms(passage.title), _terms(passage.text)) for passage in passages]
    weights = {}
    for term in query:
        found = sum(term in title or term in body for _, title, body in indexed)
        if found:
            weights[term] = math.log(1 + len(indexed) / found)
    scored = [
        (sum(w * (3 * (t in title) + (t in body)) for t, w in weights.items()), passage)
        for passage, title, body in indexed
    ]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [passage for score, passage in scored[:limit] if score > 0]


def _summary() -> list[Passage]:
    sections = SUMMARY_PATH.read_text(encoding="utf-8").split("\n## ")[1:]
    passages = []
    for section in sections:
        title, _, body = section.partition("\n")
        passages.append(Passage(title.strip(), body.strip()))
    return passages


def _local_copy(path: Path | None) -> list[Passage]:
    """Split the user's own copy of the standard (plain text) into fragments."""
    if path is None or not path.is_file():
        return []
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ReqsAsistantError(f"Cannot read {path}: {exc}") from exc
    if data.startswith(b"%PDF"):
        raise ReqsAsistantError(f"{path} is a PDF: convert it to text with pdftotext")

    passages: list[Passage] = []
    lines: list[str] = []
    size, first = 0, 1
    all_lines = data.decode("utf-8", "replace").splitlines()
    for number, line in enumerate(all_lines, start=1):
        lines.append(line)
        size += len(line) + 1
        if size >= FRAGMENT_CHARS or number == len(all_lines):
            text = "\n".join(lines).strip()[: 2 * FRAGMENT_CHARS]
            if text:
                passages.append(Passage(f"Copia local, líneas {first}-{number}", text))
            lines, size, first = [], 0, number + 1
    return passages


class StandardAssistant:
    def __init__(self, engine: AIEngine, local_path: Path | None = None) -> None:
        self._engine = engine
        self._local_path = local_path

    def ask(self, question: str) -> StandardAnswer:
        """Answer a question about DO-178C. Nothing is stored."""
        summary = _summary()
        query = _terms(question)
        selected = _rank(summary, query, SUMMARY_SECTIONS) or summary[:1]
        # Titles of the best sections add the English terms used by the standard.
        expanded = query.union(*(_terms(passage.title) for passage in selected[:2]))
        local = _rank(_local_copy(self._local_path), expanded, LOCAL_FRAGMENTS)
        passages = selected + local
        excerpts = "\n\n".join(f"[{p.title}]\n{p.text}" for p in passages)
        answer = self._engine.generate(
            prompts.standard_prompt(question, excerpts), system=prompts.SYSTEM_STANDARD_EXPERT
        )
        return StandardAnswer(answer.strip(), tuple(p.title for p in passages), bool(local))
