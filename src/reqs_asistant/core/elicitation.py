"""Requirement Elicitation Module: turns stakeholder or design text into HLR/LLR."""

from __future__ import annotations

from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.errors import ElicitationError
from reqs_asistant.models import LinkType, Requirement, RequirementLevel
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix
from reqs_asistant.core.sandbox_manager import SandboxManager

_TITLE_FALLBACK_LENGTH = 60


class RequirementElicitationModule:
    def __init__(
        self,
        engine: AIEngine,
        repository: RequirementRepository,
        matrix: TraceabilityMatrix,
    ) -> None:
        self._engine = engine
        self._repository = repository
        self._matrix = matrix
        self._sandbox = SandboxManager()

    def elicit(
        self,
        source_text: str,
        *,
        level: RequirementLevel | str = RequirementLevel.HLR,
        parent_id: str | None = None,
    ) -> list[Requirement]:
        """Ask the AI engine for atomic requirements and store them.

        HLRs come from stakeholder needs; LLRs refine an existing HLR (``parent_id``) using
        design information. Nothing is stored unless the whole AI answer is valid.
        """
        if not source_text.strip():
            raise ElicitationError("The input text is empty")
        level = RequirementLevel(level)
        parent: Requirement | None = None
        if level == RequirementLevel.LLR:
            parent = self._repository.get(parent_id) if parent_id else None
            if parent is None or parent.level != RequirementLevel.HLR:
                raise ElicitationError(
                    f"LLR elicitation needs an existing HLR as parent (got {parent_id!r})"
                )
            prompt = prompts.llr_prompt(parent, source_text)
        elif parent_id is not None:
            raise ElicitationError("HLRs cannot have a parent requirement")
        else:
            prompt = prompts.hlr_prompt(source_text)

        # Connection to opencode (placeholder for future integration)
        raw = self._engine.generate(
            prompt, system=prompts.SYSTEM_REQUIREMENTS_ENGINEER, json_mode=True
        )
        items = _parse_requirements(raw)

        created: list[Requirement] = []
        for item in items:
            requirement = self._repository.add(
                Requirement(
                    id=self._repository.next_id(level),
                    level=level,
                    parent_id=parent.id if parent else None,
                    source=source_text.strip(),
                    **item,
                )
            )
            if parent is not None:
                self._matrix.link(parent.id, requirement.id, LinkType.REFINES)
            created.append(requirement)
        
        if created:
            self._sandbox.generate_files(created)
            
        return created



def _parse_requirements(raw: str) -> list[dict[str, str]]:
    try:
        data: Any = extract_json(raw)
    except ValueError as exc:
        raise ElicitationError(f"The AI engine returned invalid JSON ({exc})") from exc
    items = data.get("requirements") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise ElicitationError("The AI engine returned no requirements")

    parsed: list[dict[str, str]] = []
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict) or not str(item.get("text") or "").strip():
            raise ElicitationError(f"Requirement #{number} in the AI answer has no 'text'")
        text = " ".join(str(item["text"]).split())
        title = " ".join(str(item.get("title") or "").split()) or text[:_TITLE_FALLBACK_LENGTH]
        rationale = " ".join(str(item.get("rationale") or "").split())
        parsed.append({"title": title, "text": text, "rationale": rationale})
    return parsed
