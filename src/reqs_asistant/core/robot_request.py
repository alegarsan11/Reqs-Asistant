"""Asks the AI engine whether a message requests tests and which new need it carries."""

from __future__ import annotations

import re
from dataclasses import dataclass

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.errors import ElicitationError

_REQUIREMENT_ID = re.compile(r"\b[HL]LR-\d+\b", re.IGNORECASE)


@dataclass(frozen=True)
class RobotRequest:
    requested: bool
    need_text: str  # new stakeholder input; empty if the message only asks for tests
    ids: tuple[str, ...] = ()


def _taken_from(text: str, message: str) -> bool:
    """True if the words of ``text`` appear in ``message`` in the same order."""
    words = iter(re.findall(r"\w+", message.lower()))
    return all(word in words for word in re.findall(r"\w+", text.lower()))


def parse_request(engine: AIEngine, message: str) -> RobotRequest:
    message = message.strip()
    if not message:
        raise ElicitationError("The input text is empty")
    raw = engine.generate(
        prompts.intent_prompt(message), system=prompts.SYSTEM_INTENT_CLASSIFIER, json_mode=True
    )
    try:
        data = extract_json(raw)
    except ValueError as exc:
        raise ElicitationError(f"The AI engine returned invalid JSON ({exc})") from exc
    wanted = data.get("wants_tests") if isinstance(data, dict) else None
    if not isinstance(wanted, bool):
        raise ElicitationError("The AI engine did not say whether tests are requested")
    if not wanted:
        return RobotRequest(False, message)
    need = str(data.get("need_text") or "").strip()
    if not _taken_from(need, message):
        raise ElicitationError(
            "The AI engine changed the text of the need: ask for the tests in a separate message"
        )
    ids = tuple(dict.fromkeys(i.upper() for i in _REQUIREMENT_ID.findall(message)))
    return RobotRequest(True, need, ids)
