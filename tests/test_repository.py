import sqlite3

import pytest

from reqs_asistant.errors import RepositoryError
from reqs_asistant.models import Requirement, RequirementLevel
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository

HLR = RequirementLevel.HLR
LLR = RequirementLevel.LLR


def make_hlr(requirement_id="HLR-001"):
    return Requirement(
        id=requirement_id,
        level=HLR,
        title="Low altitude alert",
        text="The system shall raise an alert when altitude is below 500 ft.",
    )


def test_add_and_get_roundtrip(repository):
    stored = repository.add(make_hlr())
    assert repository.get("HLR-001") == stored


def test_get_unknown_returns_none(repository):
    assert repository.get("HLR-999") is None


def test_next_id_is_sequential_per_level(repository):
    assert repository.next_id(HLR) == "HLR-001"
    repository.add(make_hlr("HLR-001"))
    repository.add(make_hlr("HLR-007"))
    assert repository.next_id(HLR) == "HLR-008"
    assert repository.next_id(LLR) == "LLR-001"


def test_llr_must_refine_an_existing_hlr(repository):
    with pytest.raises(RepositoryError):
        repository.add(Requirement(id="LLR-001", level=LLR, title="t", text="x", parent_id="HLR-404"))
    repository.add(make_hlr())
    child = Requirement(id="LLR-001", level=LLR, title="t", text="x", parent_id="HLR-001")
    assert repository.add(child).parent_id == "HLR-001"


def test_hlr_cannot_have_a_parent(repository):
    repository.add(make_hlr())
    with pytest.raises(RepositoryError):
        repository.add(Requirement(id="HLR-002", level=HLR, title="t", text="x", parent_id="HLR-001"))


def test_duplicate_id_is_rejected(repository):
    repository.add(make_hlr())
    with pytest.raises(RepositoryError):
        repository.add(make_hlr())


def test_list_all_orders_by_level_and_id(repository):
    repository.add(make_hlr("HLR-002"))
    repository.add(make_hlr("HLR-001"))
    repository.add(Requirement(id="LLR-001", level=LLR, title="t", text="x", parent_id="HLR-001"))
    assert [r.id for r in repository.list_all()] == ["HLR-001", "HLR-002", "LLR-001"]
    assert [r.id for r in repository.list_all(LLR)] == ["LLR-001"]


def test_data_survives_reconnection(tmp_path):
    db_path = tmp_path / "data" / "reqs.db"
    conn = connect(db_path)
    RequirementRepository(conn).add(make_hlr())
    conn.close()

    conn = connect(db_path)
    try:
        assert RequirementRepository(conn).get("HLR-001").title == "Low altitude alert"
    finally:
        conn.close()


def test_old_database_is_migrated(tmp_path):
    old_path = tmp_path / "old.db"
    # First schema, written by hand: DROP COLUMN needs SQLite 3.35 and Debian 11 has 3.34.
    old = sqlite3.connect(old_path)
    old.execute(
        "CREATE TABLE requirements (id TEXT PRIMARY KEY, level TEXT NOT NULL, "
        "title TEXT NOT NULL, text TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '', "
        "parent_id TEXT, source TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)"
    )
    old.execute("CREATE TABLE artifacts (id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                "location TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL)")
    old.commit()
    old.close()

    migrated = connect(old_path)
    try:
        repository = RequirementRepository(migrated)
        repository.add(
            Requirement(id="HLR-001", level=HLR, title="t", text="x", preconditions=("p",))
        )
        assert repository.get("HLR-001").preconditions == ("p",)
    finally:
        migrated.close()
