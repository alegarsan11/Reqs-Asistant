"""History of requirement validations, so the evolution of a requirement can be followed."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass

from reqs_asistant.models import utc_now


@dataclass(frozen=True)
class ValidationEntry:
    requirement_id: str
    text: str
    verdict: str
    report: dict
    validated_at: str


class ValidationHistory:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def record(self, requirement_id: str, text: str, report: object) -> ValidationEntry:
        """Store a ``ValidationReport`` (any dataclass with a ``verdict``)."""
        data = asdict(report)  # type: ignore[call-overload]
        entry = ValidationEntry(requirement_id, text, data.get("verdict", ""), data, utc_now())
        with self._conn:
            self._conn.execute(
                "INSERT INTO validations (requirement_id, text, verdict, report, validated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (requirement_id, text, entry.verdict, json.dumps(data, ensure_ascii=False),
                 entry.validated_at),
            )
        return entry

    def history(self, requirement_id: str) -> list[ValidationEntry]:
        """Validations of the requirement, oldest first."""
        rows = self._conn.execute(
            "SELECT * FROM validations WHERE requirement_id = ? ORDER BY id", (requirement_id,)
        )
        return [_entry(row) for row in rows]

    def latest(self) -> dict[str, ValidationEntry]:
        """Last validation of every requirement that has been validated."""
        rows = self._conn.execute(
            "SELECT * FROM validations WHERE id IN "
            "(SELECT MAX(id) FROM validations GROUP BY requirement_id) ORDER BY requirement_id"
        )
        return {row["requirement_id"]: _entry(row) for row in rows}


def _entry(row: sqlite3.Row) -> ValidationEntry:
    return ValidationEntry(
        row["requirement_id"], row["text"], row["verdict"], json.loads(row["report"]),
        row["validated_at"],
    )
