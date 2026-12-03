"""SQLite connection and schema shared by the repository and the traceability matrix."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS requirements (
    id          TEXT PRIMARY KEY,
    level       TEXT NOT NULL CHECK (level IN ('HLR', 'LLR')),
    title       TEXT NOT NULL,
    text        TEXT NOT NULL,
    rationale   TEXT NOT NULL DEFAULT '',
    parent_id   TEXT REFERENCES requirements(id),
    source      TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS artifacts (
    id          TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    location    TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trace_links (
    source_id   TEXT NOT NULL,
    target_id   TEXT NOT NULL,
    link_type   TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (source_id, target_id, link_type)
);

CREATE TABLE IF NOT EXISTS validations (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    requirement_id TEXT NOT NULL,
    text           TEXT NOT NULL,
    verdict        TEXT NOT NULL,
    report         TEXT NOT NULL,
    validated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS test_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    test_id     TEXT NOT NULL,
    status      TEXT NOT NULL,
    message     TEXT NOT NULL DEFAULT '',
    executed_at TEXT NOT NULL
);
"""

MEMORY = ":memory:"

# Columns added after the first schema; list values are stored as JSON text.
_ADDED_COLUMNS = {
    "preconditions": "TEXT NOT NULL DEFAULT '[]'",
    "trigger": "TEXT NOT NULL DEFAULT ''",
    "postconditions": "TEXT NOT NULL DEFAULT '[]'",
    "acceptance_criteria": "TEXT NOT NULL DEFAULT '[]'",
    "priority": "TEXT NOT NULL DEFAULT ''",
    "verification_method": "TEXT NOT NULL DEFAULT ''",
}


_ADDED_ARTIFACT_COLUMNS = {"name": "TEXT NOT NULL DEFAULT ''"}


def _migrate(conn: sqlite3.Connection) -> None:
    for table, columns in (
        ("requirements", _ADDED_COLUMNS),
        ("artifacts", _ADDED_ARTIFACT_COLUMNS),
    ):
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        with conn:
            for name, definition in columns.items():
                if name not in existing:
                    conn.execute(f'ALTER TABLE {table} ADD COLUMN "{name}" {definition}')


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (and create if needed) the reqs-asistant database."""
    if str(path) != MEMORY:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn
