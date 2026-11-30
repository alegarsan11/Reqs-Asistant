"""Requirement Repository: persistence of HLR/LLR."""

from __future__ import annotations

import json
import sqlite3

from reqs_asistant.errors import RepositoryError
from reqs_asistant.models import Requirement, RequirementLevel


class RequirementRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def add(self, requirement: Requirement) -> Requirement:
        """Store a requirement. An LLR must refine an existing HLR; an HLR has no parent."""
        if requirement.level == RequirementLevel.LLR:
            parent = self.get(requirement.parent_id) if requirement.parent_id else None
            if parent is None or parent.level != RequirementLevel.HLR:
                raise RepositoryError(
                    f"LLR {requirement.id} must refine an existing HLR "
                    f"(parent_id={requirement.parent_id!r})"
                )
        elif requirement.parent_id is not None:
            raise RepositoryError(f"HLR {requirement.id} cannot have a parent requirement")
        try:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO requirements "
                    "(id, level, title, text, rationale, parent_id, source, created_at, "
                    'preconditions, "trigger", postconditions, acceptance_criteria, '
                    "priority, verification_method) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        requirement.id,
                        str(requirement.level),
                        requirement.title,
                        requirement.text,
                        requirement.rationale,
                        requirement.parent_id,
                        requirement.source,
                        requirement.created_at,
                        json.dumps(requirement.preconditions),
                        requirement.trigger,
                        json.dumps(requirement.postconditions),
                        json.dumps(requirement.acceptance_criteria),
                        requirement.priority,
                        requirement.verification_method,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise RepositoryError(f"Requirement {requirement.id} already exists") from exc
        return requirement

    def get(self, requirement_id: str) -> Requirement | None:
        row = self._conn.execute(
            "SELECT * FROM requirements WHERE id = ?", (requirement_id,)
        ).fetchone()
        return _to_requirement(row) if row else None

    def list_all(self, level: RequirementLevel | None = None) -> list[Requirement]:
        if level is None:
            cursor = self._conn.execute("SELECT * FROM requirements ORDER BY level, id")
        else:
            cursor = self._conn.execute(
                "SELECT * FROM requirements WHERE level = ? ORDER BY id", (str(level),)
            )
        return [_to_requirement(row) for row in cursor.fetchall()]

    def next_id(self, level: RequirementLevel) -> str:
        level = RequirementLevel(level)
        rows = self._conn.execute(
            "SELECT id FROM requirements WHERE level = ?", (str(level),)
        ).fetchall()
        numbers = [
            int(suffix)
            for suffix in (row["id"].rsplit("-", 1)[-1] for row in rows)
            if suffix.isdigit()
        ]
        return f"{level}-{max(numbers, default=0) + 1:03d}"


def _to_requirement(row: sqlite3.Row) -> Requirement:
    return Requirement(
        id=row["id"],
        level=RequirementLevel(row["level"]),
        title=row["title"],
        text=row["text"],
        rationale=row["rationale"],
        parent_id=row["parent_id"],
        source=row["source"],
        created_at=row["created_at"],
        preconditions=tuple(json.loads(row["preconditions"])),
        trigger=row["trigger"],
        postconditions=tuple(json.loads(row["postconditions"])),
        acceptance_criteria=tuple(json.loads(row["acceptance_criteria"])),
        priority=row["priority"],
        verification_method=row["verification_method"],
    )
