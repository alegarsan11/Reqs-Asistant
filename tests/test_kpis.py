import sqlite3

import pytest

from reqs_asistant.core.kpis import ea_kpis, local_kpis
from reqs_asistant.errors import KpiError
from reqs_asistant.models import (
    ArtifactKind,
    ExecutionRecord,
    LinkType,
    Requirement,
    RequirementLevel,
)


def _counts(report):
    return {m["label"]: (m["count"], m["total"]) for m in report["metrics"]}


def test_local_kpis(repository, matrix):
    repository.add(
        Requirement(
            "HLR-001", RequirementLevel.HLR, "A", "The system shall A.",
            acceptance_criteria=("A is done",), priority="High",
        )
    )
    repository.add(Requirement("HLR-002", RequirementLevel.HLR, "B", "The system shall B."))
    repository.add(
        Requirement("LLR-001", RequirementLevel.LLR, "C", "C shall run.", parent_id="HLR-001")
    )
    matrix.register_artifact("SC-1", ArtifactKind.SCENARIO)
    matrix.link("HLR-001", "SC-1", LinkType.VERIFIED_BY)
    matrix.link("SC-1", "T-1", LinkType.IMPLEMENTED_BY)
    matrix.record_result(ExecutionRecord("T-1", "PASS"))

    report = local_kpis(repository, matrix)

    counts = _counts(report)
    assert counts["Requirements"] == (3, None)
    assert counts["HLR refined by LLR"] == (1, 2)
    assert counts["HLR with tests"] == (1, 2)
    assert counts["HLR with passing tests"] == (1, 2)
    assert counts["With acceptance criteria"] == (1, 3)
    priority = next(b for b in report["breakdowns"] if b["label"] == "Priority")
    assert priority["items"] == {"High": 1, "Not set": 2}


def test_ea_kpis(tmp_path):
    path = tmp_path / "model.qea"
    db = sqlite3.connect(path)
    db.executescript(
        """
        CREATE TABLE t_object (Object_ID INTEGER, Object_Type TEXT, Status TEXT,
                               Stereotype TEXT, Note TEXT);
        CREATE TABLE t_connector (Connector_Type TEXT, Start_Object_ID INTEGER,
                                  End_Object_ID INTEGER);
        INSERT INTO t_object VALUES (1, 'Requirement', 'Approved', 'HLR', 'Described');
        INSERT INTO t_object VALUES (2, 'Requirement', 'Proposed', NULL, NULL);
        INSERT INTO t_object VALUES (3, 'Class', 'Approved', NULL, NULL);
        INSERT INTO t_connector VALUES ('Realisation', 3, 1);
        INSERT INTO t_connector VALUES ('NoteLink', 3, 2);
        """
    )
    db.commit()
    db.close()

    counts = _counts(ea_kpis(path))

    assert counts["Requirements"] == (2, None)
    assert counts["With description"] == (1, 2)
    assert counts["With relationships"] == (1, 2)
    assert counts["Approved"] == (1, 2)


def test_ea_kpis_rejects_missing_or_invalid_files(tmp_path):
    with pytest.raises(KpiError):
        ea_kpis(tmp_path / "missing.qea")
    invalid = tmp_path / "model.eap"
    invalid.write_bytes(b"not a sqlite database" * 20)
    with pytest.raises(KpiError):
        ea_kpis(invalid)
