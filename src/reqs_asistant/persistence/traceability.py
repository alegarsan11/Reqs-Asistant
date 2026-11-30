"""Traceability Matrix: DO-178C (DAL-D) evidence linking requirements, tests and results.

Chain: requirement --VERIFIED_BY--> Gherkin scenario --IMPLEMENTED_BY--> Robot test --> result.
HLR --REFINES--> LLR links are recorded too. DAL-D requires the HLRs to be verified by
requirements-based tests; ``compliance_gaps`` lists the HLRs that are not (yet).
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from reqs_asistant.models import (
    ArtifactKind,
    ExecutionRecord,
    LinkType,
    RequirementLevel,
    TraceRow,
    TraceStatus,
    utc_now,
)
from reqs_asistant.persistence.repository import RequirementRepository

CSV_HEADER = ("requirement", "level", "parent", "title", "scenarios", "robot_tests", "status")


class TraceabilityMatrix:
    def __init__(self, conn: sqlite3.Connection, repository: RequirementRepository) -> None:
        self._conn = conn
        self._repository = repository

    # --- data recorded by the engineering and execution modules -------------------------

    def register_artifact(self, artifact_id: str, kind: ArtifactKind, location: str = "") -> None:
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO artifacts (id, kind, location, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (artifact_id, str(kind), location, utc_now()),
            )

    def link(self, source_id: str, target_id: str, link_type: LinkType) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO trace_links (source_id, target_id, link_type, created_at) "
                "VALUES (?, ?, ?, ?)",
                (source_id, target_id, str(link_type), utc_now()),
            )

    def unlink_all(self, source_id: str, link_type: LinkType) -> None:
        with self._conn:
            self._conn.execute(
                "DELETE FROM trace_links WHERE source_id = ? AND link_type = ?",
                (source_id, str(link_type)),
            )

    def record_result(self, record: ExecutionRecord) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO test_results (test_id, status, message, executed_at) "
                "VALUES (?, ?, ?, ?)",
                (record.test_id, record.status, record.message, utc_now()),
            )

    # --- queries ------------------------------------------------------------------------

    def targets(self, source_id: str, link_type: LinkType) -> list[str]:
        rows = self._conn.execute(
            "SELECT target_id FROM trace_links WHERE source_id = ? AND link_type = ? "
            "ORDER BY target_id",
            (source_id, str(link_type)),
        ).fetchall()
        return [row["target_id"] for row in rows]

    def latest_status(self, test_id: str) -> str | None:
        row = self._conn.execute(
            "SELECT status FROM test_results WHERE test_id = ? ORDER BY id DESC LIMIT 1",
            (test_id,),
        ).fetchone()
        return row["status"] if row else None

    def rows(self) -> list[TraceRow]:
        rows = []
        for requirement in self._repository.list_all():
            scenarios = self.targets(requirement.id, LinkType.VERIFIED_BY)
            tests = [
                test
                for scenario in scenarios
                for test in self.targets(scenario, LinkType.IMPLEMENTED_BY)
            ]
            rows.append(
                TraceRow(
                    requirement_id=requirement.id,
                    level=requirement.level,
                    title=requirement.title,
                    parent_id=requirement.parent_id,
                    scenarios=tuple(scenarios),
                    tests=tuple(tests),
                    status=_aggregate([self.latest_status(test) for test in tests]),
                )
            )
        return rows

    def compliance_gaps(self) -> list[TraceRow]:
        """HLRs not verified by passing tests (DO-178C DAL-D)."""
        return [
            row
            for row in self.rows()
            if row.level == RequirementLevel.HLR and row.status != TraceStatus.PASS
        ]

    # --- exports ------------------------------------------------------------------------

    def to_markdown(self) -> str:
        lines = [
            "| Requirement | Level | Parent | Title | Scenarios | Robot tests | Status |",
            "|---|---|---|---|---|---|---|",
        ]
        for row in self.rows():
            cells = [
                row.requirement_id,
                str(row.level),
                row.parent_id or "",
                row.title,
                ", ".join(row.scenarios),
                ", ".join(row.tests),
                str(row.status),
            ]
            lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |")
        return "\n".join(lines)

    def export_csv(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(CSV_HEADER)
            for row in self.rows():
                writer.writerow(
                    [
                        row.requirement_id,
                        str(row.level),
                        row.parent_id or "",
                        row.title,
                        ";".join(row.scenarios),
                        ";".join(row.tests),
                        str(row.status),
                    ]
                )
        return path


def _aggregate(statuses: list[str | None]) -> TraceStatus:
    if not statuses:
        return TraceStatus.NOT_COVERED
    if any(status == "FAIL" for status in statuses):
        return TraceStatus.FAIL
    if all(status == "PASS" for status in statuses):
        return TraceStatus.PASS
    return TraceStatus.PENDING
