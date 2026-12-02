"""Requirement Elicitation Module: turns stakeholder or design text into HLR/LLR."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.core.robot_request import parse_request
from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.errors import ElicitationError
from reqs_asistant.models import LinkType, Requirement, RequirementLevel
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix

_TITLE_FALLBACK_LENGTH = 60


@dataclass(frozen=True)
class ChatOutcome:
    requirements: list[Requirement]
    suites: tuple[Path, ...] = ()


class RequirementElicitationModule:
    def __init__(
        self,
        engine: AIEngine,
        repository: RequirementRepository,
        matrix: TraceabilityMatrix,
        sandbox: SandboxManager | None = None,
    ) -> None:
        self._engine = engine
        self._repository = repository
        self._matrix = matrix
        self._sandbox = sandbox or SandboxManager()

    def handle(self, message: str) -> ChatOutcome:
        """Elicit requirements and, only if the message asks for them, generate their tests."""
        request = parse_request(self._engine, message)
        if not request.requested:
            return ChatOutcome(self.elicit(message))
        if request.need_text:
            requirements = self.elicit(request.need_text)
        else:
            requirements = self._existing(request.ids)
        return ChatOutcome(requirements, tuple(self.generate_tests(requirements)))

    def generate_tests(self, requirements: list[Requirement]) -> list[Path]:
        """Gherkin features and Robot Framework suites of ``requirements``, in the sandbox."""
        generator = GherkinGenerator(self._engine, self._matrix, self._sandbox.base_dir)
        return [generator.generate_tests(requirement) for requirement in requirements]

    def _existing(self, ids: tuple[str, ...]) -> list[Requirement]:
        if not ids:
            requirements = self._repository.list_all()
            if not requirements:
                raise ElicitationError("There are no requirements yet: describe the need first")
            return requirements
        requirements = []
        for requirement_id in ids:
            requirement = self._repository.get(requirement_id)
            if requirement is None:
                raise ElicitationError(f"Unknown requirement {requirement_id}")
            requirements.append(requirement)
        return requirements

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
            self._sandbox.generate_files(self._repository.list_all())
            
        return created



def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _clean_list(value: Any) -> tuple[str, ...]:
    """Accept a list or a single string, as small models do not always respect the shape."""
    items = value if isinstance(value, list) else [value]
    return tuple(text for text in (_clean(item) for item in items) if text)


def _parse_requirements(raw: str) -> list[dict[str, Any]]:
    try:
        data: Any = extract_json(raw)
    except ValueError as exc:
        raise ElicitationError(f"The AI engine returned invalid JSON ({exc})") from exc
    items = data.get("requirements") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise ElicitationError("The AI engine returned no requirements")

    parsed: list[dict[str, Any]] = []
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict) or not str(item.get("text") or "").strip():
            raise ElicitationError(f"Requirement #{number} in the AI answer has no 'text'")
        text = " ".join(str(item["text"]).split())
        title = " ".join(str(item.get("title") or "").split()) or text[:_TITLE_FALLBACK_LENGTH]
        rationale = " ".join(str(item.get("rationale") or "").split())
        parsed.append(
            {
                "title": title,
                "text": text,
                "rationale": rationale,
                "preconditions": _clean_list(item.get("preconditions")),
                "trigger": _clean(item.get("trigger")),
                "postconditions": _clean_list(item.get("postconditions")),
                "acceptance_criteria": _clean_list(item.get("acceptance_criteria")),
                "priority": _clean(item.get("priority")),
                "verification_method": _clean(item.get("verification_method")),
            }
        )
    return parsed
