"""Requirement Validator: reviews a pasted requirement against a DO-178C based checklist."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.errors import ValidationError
from reqs_asistant.models import RequirementLevel

STATUSES = ("CUMPLE", "MEJORABLE", "FALTA", "NO_APLICA", "NO_EVALUABLE")
_NOT_EVALUATED = "El modelo no dio una evaluación válida de este criterio."


@dataclass(frozen=True)
class Criterion:
    id: str
    name: str
    objective: str  # letter of DO-178C 6.3.1 (HLR) / 6.3.2 (LLR), or a full section number
    question: str

    def reference(self, level: RequirementLevel) -> str:
        if len(self.objective) > 1:
            return f"DO-178C §{self.objective}"
        section = "6.3.1" if level == RequirementLevel.HLR else "6.3.2"
        return f"DO-178C §{section}.{self.objective}"


# Own summary of the review objectives. References are fixed here, never taken from the model.
CRITERIA = (
    Criterion(
        "PARENT", "Cumplimiento con requisitos superiores", "a",
        "Does it satisfy the requirements it comes from (system requirements for an HLR, "
        "high-level requirements for an LLR)?",
    ),
    Criterion(
        "UNAMBIGUOUS", "Precisión y ausencia de ambigüedad", "b",
        "Is it precise, with a single interpretation, defined terms, units and no vague words?",
    ),
    Criterion(
        "CONDITIONS", "Condiciones, disparador y respuesta", "b",
        "Are the preconditions, operating modes, trigger and expected response complete?",
    ),
    Criterion(
        "TARGET", "Compatibilidad con el computador destino", "c",
        "Are relevant timing, resource and hardware or software interface constraints stated "
        "and feasible?",
    ),
    Criterion(
        "VERIFIABLE", "Verificabilidad", "d",
        "Can it be verified objectively, with measurable limits and tolerances?",
    ),
    Criterion(
        "ATOMIC", "Atomicidad (estándar de requisitos)", "e",
        "Does it state exactly one requirement?",
    ),
    Criterion(
        "FORM", "Redacción normativa (estándar de requisitos)", "e",
        "Does it name the system or component and use a mandatory form such as 'shall'?",
    ),
    Criterion(
        "DESIGN_FREE", "Sin implementación innecesaria (estándar de requisitos)", "e",
        "Does it avoid design or implementation details that are not appropriate for its level?",
    ),
    Criterion(
        "TRACEABILITY", "Trazabilidad", "f",
        "Is it identified and traced to its source, or declared as a derived requirement "
        "with a rationale?",
    ),
    Criterion(
        "ALGORITHM", "Exactitud de algoritmos", "g",
        "If it involves calculations or algorithms, are their accuracy and behaviour at "
        "limits and discontinuities defined?",
    ),
    Criterion(
        "ROBUSTNESS", "Comportamiento ante condiciones anormales", "6.4.2.2",
        "Is the response to invalid inputs, failures and out-of-range conditions defined, "
        "so that robustness test cases can be derived?",
    ),
)


@dataclass(frozen=True)
class Finding:
    criterion: str
    name: str
    reference: str
    status: str
    why: str
    suggestion: str


@dataclass(frozen=True)
class ValidationReport:
    level: str
    findings: tuple[Finding, ...]
    proposed_text: str


class RequirementValidator:
    def __init__(self, engine: AIEngine) -> None:
        self._engine = engine

    def validate(
        self, text: str, level: RequirementLevel | str = RequirementLevel.HLR
    ) -> ValidationReport:
        """Review ``text`` against every criterion. Nothing is stored."""
        if not text.strip():
            raise ValidationError("The requirement text is empty")
        level = RequirementLevel(level)
        checklist = "\n".join(f"- {c.id}: {c.question}" for c in CRITERIA)
        raw = self._engine.generate(
            prompts.validation_prompt(text, str(level), checklist),
            system=prompts.SYSTEM_REQUIREMENTS_REVIEWER,
            json_mode=True,
        )
        return _parse_report(raw, level)


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _parse_report(raw: str, level: RequirementLevel) -> ValidationReport:
    try:
        data: Any = extract_json(raw)
    except ValueError as exc:
        raise ValidationError(f"The AI engine returned invalid JSON ({exc})") from exc
    items = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValidationError("The AI engine returned no findings")
    answers = {
        _clean(item.get("criterion")).upper(): item for item in items if isinstance(item, dict)
    }

    findings = []
    evaluated = 0
    for criterion in CRITERIA:
        item = answers.get(criterion.id, {})
        status = _clean(item.get("status")).upper()
        if status in STATUSES:
            evaluated += 1
            why, suggestion = _clean(item.get("why")), _clean(item.get("suggestion"))
        else:
            status, why, suggestion = "NO_EVALUABLE", _NOT_EVALUATED, ""
        findings.append(
            Finding(
                criterion.id, criterion.name, criterion.reference(level), status, why, suggestion
            )
        )
    if not evaluated:
        raise ValidationError("The AI engine did not evaluate any criterion")
    return ValidationReport(str(level), tuple(findings), _clean(data.get("proposed_text")))
