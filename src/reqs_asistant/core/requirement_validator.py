"""Requirement Validator: reviews a pasted requirement against a DO-178C based checklist."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.core.requirement_checks import Check, check_requirement
from reqs_asistant.core.standard_assistant import find_excerpts, format_excerpts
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
        """Clause of DO-178C and objective of Annex A this criterion traces to."""
        high = level == RequirementLevel.HLR
        if len(self.objective) > 1:
            # Robustness: Table A-6, objective 2 (HLR) or 4 (LLR).
            return f"DO-178C §{self.objective} · Tabla A-6 obj. {2 if high else 4}"
        section, table = ("6.3.1", "A-3") if high else ("6.3.2", "A-4")
        number = "abcdefg".index(self.objective) + 1
        return f"DO-178C §{section}.{self.objective} · Tabla {table} obj. {number}"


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
    evidence: str = ""


@dataclass(frozen=True)
class ValidationReport:
    level: str
    findings: tuple[Finding, ...]
    proposed_text: str
    verdict: str = ""
    sources: tuple[str, ...] = ()
    checks: tuple[Check, ...] = ()


# Terms that pull the review clauses of the standard into the excerpts.
_REVIEW_QUERY = (
    "6.3.1 6.3.2 5.1 requisitos revisión high-level low-level requirements review "
    "verificabilidad trazabilidad robustez tabla A-3 A-4 A-6 estándares"
)
EXCERPT_SECTIONS = 6
# Worst first: a check can raise the status the AI gave, never lower it.
_SEVERITY = ("FALTA", "MEJORABLE", "NO_EVALUABLE", "CUMPLE", "NO_APLICA")


def verdict(findings: tuple[Finding, ...]) -> str:
    """Overall result, computed from the findings and never taken from the model."""
    statuses = {finding.status for finding in findings}
    if "FALTA" in statuses:
        return "NO_CUMPLE"
    if "MEJORABLE" in statuses:
        return "CUMPLE_CON_OBSERVACIONES"
    if "NO_EVALUABLE" in statuses:
        return "CUMPLE_PARCIALMENTE_EVALUADO"
    return "CUMPLE"


class RequirementValidator:
    def __init__(self, engine: AIEngine, standard_path: Path | None = None) -> None:
        self._engine = engine
        self._standard_path = standard_path

    def validate(
        self,
        text: str,
        level: RequirementLevel | str = RequirementLevel.HLR,
        *,
        parent_text: str = "",
        derived: bool = False,
        rationale: str = "",
    ) -> ValidationReport:
        """Review ``text`` against every criterion. Nothing is stored.

        ``parent_text`` is the requirement it refines, so compliance with it can be judged.
        A ``derived`` requirement has no parent and must give a ``rationale``.
        """
        if not text.strip():
            raise ValidationError("The requirement text is empty")
        level = RequirementLevel(level)
        checks = check_requirement(text, derived=derived, rationale=rationale)
        checklist = "\n".join(
            f"- {c.id} ({c.reference(level)}): {c.question}" for c in CRITERIA
        )
        passages = find_excerpts(
            f"{_REVIEW_QUERY} {level} {text}", self._standard_path, EXCERPT_SECTIONS
        )
        raw = self._engine.generate(
            prompts.validation_prompt(
                text,
                str(level),
                checklist,
                format_excerpts(passages),
                context=_context(level, parent_text, derived, rationale, checks),
            ),
            system=prompts.SYSTEM_REQUIREMENTS_REVIEWER,
            json_mode=True,
        )
        report = _parse_report(raw, level)
        findings = _apply_checks(report.findings, checks)
        return ValidationReport(
            report.level,
            findings,
            report.proposed_text,
            verdict(findings),
            tuple(p.title for p in passages),
            tuple(checks),
        )


def _context(
    level: RequirementLevel, parent_text: str, derived: bool, rationale: str, checks: list[Check]
) -> str:
    """What the reviewer knows besides the requirement itself."""
    lines = []
    parent = "system requirement" if level == RequirementLevel.HLR else "high-level requirement"
    if parent_text.strip():
        lines.append(f'Parent {parent} it must comply with:\n"""\n{parent_text.strip()}\n"""')
    if derived:
        lines.append(
            "It is declared a derived requirement (no parent). "
            + (f"Rationale given: {rationale.strip()}" if rationale.strip() else "No rationale.")
        )
    elif rationale.strip():
        lines.append(f"Rationale: {rationale.strip()}")
    if checks:
        found = "\n".join(f"- {c.criterion}: {c.message}" for c in checks)
        lines.append(f"Automatic checks already found these defects:\n{found}")
    return "\n\n".join(lines)


def _apply_checks(findings: tuple[Finding, ...], checks: list[Check]) -> tuple[Finding, ...]:
    """Raise the status of every criterion an automatic check failed."""
    by_criterion: dict[str, list[Check]] = {}
    for check in checks:
        by_criterion.setdefault(check.criterion, []).append(check)
    result = []
    for finding in findings:
        failed = by_criterion.get(finding.criterion)
        if failed:
            worst = min((c.status for c in failed), key=_SEVERITY.index)
            if _SEVERITY.index(worst) < _SEVERITY.index(finding.status):
                notes = " ".join(f"[Comprobación automática] {c.message}" for c in failed)
                why = notes if finding.status == "NO_EVALUABLE" else f"{notes} {finding.why}"
                finding = replace(finding, status=worst, why=why.strip())
        result.append(finding)
    return tuple(result)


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
            evidence = _clean(item.get("evidence"))
        else:
            status, why, suggestion, evidence = "NO_EVALUABLE", _NOT_EVALUATED, "", ""
        findings.append(
            Finding(
                criterion.id,
                criterion.name,
                criterion.reference(level),
                status,
                why,
                suggestion,
                evidence,
            )
        )
    if not evaluated:
        raise ValidationError("The AI engine did not evaluate any criterion")
    return ValidationReport(str(level), tuple(findings), _clean(data.get("proposed_text")))
