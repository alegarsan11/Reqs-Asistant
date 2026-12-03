"""Review every stored requirement against DO-178C and write a compliance report."""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from reqs_asistant.core.requirement_validator import RequirementValidator, ValidationReport
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.models import Requirement
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.validations import ValidationHistory


@dataclass(frozen=True)
class ReviewResult:
    requirement: Requirement
    report: ValidationReport | None
    error: str = ""


def review_requirements(
    repository: RequirementRepository,
    validator: RequirementValidator,
    history: ValidationHistory | None = None,
    ids: Iterable[str] | None = None,
) -> list[ReviewResult]:
    """Validate the requirements (all, or ``ids``), each one with its parent as context.

    A failure of the AI on one requirement is reported and the review goes on.
    """
    if ids is None:
        requirements = repository.list_all()
    else:
        requirements = []
        for requirement_id in ids:
            requirement = repository.get(requirement_id)
            if requirement is None:
                raise ReqsAsistantError(f"Unknown requirement: {requirement_id}")
            requirements.append(requirement)

    results = []
    for requirement in requirements:
        # The repository makes every LLR refine an HLR; an HLR's parent is a system
        # requirement, which is not stored.
        parent = repository.get(requirement.parent_id) if requirement.parent_id else None
        try:
            report = validator.validate(
                requirement.text,
                requirement.level,
                parent_text=parent.text if parent else "",
                rationale=requirement.rationale,
            )
        except ReqsAsistantError as exc:
            results.append(ReviewResult(requirement, None, str(exc)))
            continue
        if history is not None:
            history.record(requirement.id, requirement.text, report)
        results.append(ReviewResult(requirement, report))
    return results


def _cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|")


def to_markdown(results: list[ReviewResult]) -> str:
    verdicts = Counter(r.report.verdict if r.report else "ERROR" for r in results)
    lines = [
        "# Informe de cumplimiento DO-178C",
        "",
        (
            "Resultado orientativo generado por Reqs-Asistant: no sustituye la revisión "
            "independiente que exige la norma."
        ),
        "",
        " · ".join(f"{verdict}: {count}" for verdict, count in sorted(verdicts.items())),
        "",
        "| Requisito | Nivel | Veredicto | Criterios con defectos |",
        "|---|---|---|---|",
    ]
    for result in results:
        requirement = result.requirement
        if result.report is None:
            lines.append(f"| {requirement.id} | {requirement.level} | ERROR | "
                         f"{_cell(result.error)} |")
            continue
        failed = [f"{f.criterion} ({f.status})" for f in result.report.findings
                  if f.status in ("FALTA", "MEJORABLE")]
        lines.append(f"| {requirement.id} | {requirement.level} | {result.report.verdict} | "
                     f"{_cell(', '.join(failed))} |")

    for result in results:
        if result.report is None:
            continue
        requirement, report = result.requirement, result.report
        lines += ["", f"## {requirement.id}: {requirement.title}", "", f"> {requirement.text}", ""]
        if requirement.parent_id:
            lines.append(f"Padre: {requirement.parent_id}")
        lines += [f"Veredicto: **{report.verdict}**", "",
                  "| Criterio | Estado | Traza | Justificación | Evidencia | Sugerencia |",
                  "|---|---|---|---|---|---|"]
        for f in report.findings:
            lines.append(
                f"| {f.name} | {f.status} | {f.reference} | {_cell(f.why)} | "
                f"{_cell(f.evidence)} | {_cell(f.suggestion)} |"
            )
        if report.proposed_text:
            lines += ["", f"Redacción propuesta: {report.proposed_text}"]
    return "\n".join(lines) + "\n"


CSV_COLUMNS = (
    "requirement_id", "level", "verdict", "criterion", "status", "reference", "why",
    "evidence", "suggestion",
)


def export_csv(results: list[ReviewResult], path: str | Path) -> Path:
    """One row per requirement and criterion: easy to filter in a spreadsheet."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_COLUMNS)
        for result in results:
            requirement = result.requirement
            if result.report is None:
                writer.writerow([requirement.id, requirement.level, "ERROR", "", "", "",
                                 result.error, "", ""])
                continue
            for f in result.report.findings:
                writer.writerow([requirement.id, requirement.level, result.report.verdict,
                                 f.criterion, f.status, f.reference, f.why, f.evidence,
                                 f.suggestion])
    return path
