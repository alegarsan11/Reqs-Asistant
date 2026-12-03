"""KPIs of the requirements, from the local database or an Enterprise Architect repository."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from reqs_asistant.errors import KpiError
from reqs_asistant.models import RequirementLevel, TraceStatus
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix

NOT_SET = "Not set"


def local_kpis(repository: RequirementRepository, matrix: TraceabilityMatrix) -> dict:
    requirements = repository.list_all()
    rows = matrix.rows()
    hlrs = [row for row in rows if row.level == RequirementLevel.HLR]
    llrs = [row for row in rows if row.level == RequirementLevel.LLR]
    refined = {row.parent_id for row in llrs}
    return {
        "source": "local",
        "metrics": [
            _metric("Requirements", len(requirements)),
            _metric("HLR", len(hlrs)),
            _metric("LLR", len(llrs)),
            _metric("HLR refined by LLR", sum(r.requirement_id in refined for r in hlrs), len(hlrs)),
            _metric(
                "HLR with tests",
                sum(r.status != TraceStatus.NOT_COVERED for r in hlrs),
                len(hlrs),
            ),
            _metric(
                "HLR with passing tests",
                sum(r.status == TraceStatus.PASS for r in hlrs),
                len(hlrs),
            ),
            _metric(
                "With acceptance criteria",
                sum(bool(r.acceptance_criteria) for r in requirements),
                len(requirements),
            ),
        ],
        "breakdowns": [
            _breakdown("Traceability status", (str(r.status) for r in rows)),
            _breakdown("Priority", (r.priority for r in requirements)),
            _breakdown("Verification method", (r.verification_method for r in requirements)),
        ],
    }


def ea_kpis(path: Path) -> dict:
    """Read the requirements of a file based EA repository (SQLite), without modifying it."""
    if not path.is_file():
        raise KpiError(f"Enterprise Architect repository not found: {path}")
    try:
        uri = f"{path.resolve().as_uri()}?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            requirements = conn.execute(
                "SELECT Object_ID, Status, Stereotype, Note FROM t_object "
                "WHERE Object_Type = 'Requirement'"
            ).fetchall()
            connectors = conn.execute(
                "SELECT Start_Object_ID, End_Object_ID FROM t_connector "
                "WHERE Connector_Type <> 'NoteLink'"
            ).fetchall()
    except sqlite3.Error as exc:
        raise KpiError(
            f"Cannot read {path.name} as an Enterprise Architect .qea/.qeax repository: {exc}"
        ) from exc

    linked = {object_id for connector in connectors for object_id in connector}
    total = len(requirements)
    described = sum(bool((r[3] or "").strip()) for r in requirements)
    approved = sum((r[1] or "").strip().lower() == "approved" for r in requirements)
    return {
        "source": "ea",
        "metrics": [
            _metric("Requirements", total),
            _metric("With description", described, total),
            _metric("With relationships", sum(r[0] in linked for r in requirements), total),
            _metric("Approved", approved, total),
        ],
        "breakdowns": [
            _breakdown("Status", (r[1] for r in requirements)),
            _breakdown("Stereotype", (r[2] for r in requirements)),
        ],
    }


def _metric(label: str, count: int, total: int | None = None) -> dict:
    return {"label": label, "count": count, "total": total}


def _breakdown(label: str, values: Iterable[str | None]) -> dict:
    return {"label": label, "items": dict(Counter(value or NOT_SET for value in values))}
