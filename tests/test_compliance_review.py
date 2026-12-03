import csv

import pytest

from reqs_asistant.core.compliance_review import export_csv, review_requirements, to_markdown
from reqs_asistant.core.requirement_validator import RequirementValidator
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.models import Requirement, RequirementLevel
from reqs_asistant.persistence.validations import ValidationHistory

ANSWER = {
    "findings": [
        {"criterion": "VERIFIABLE", "status": "CUMPLE", "why": "500 ft", "evidence": "§6.3.1.d"}
    ],
    "proposed_text": "",
}


@pytest.fixture
def stored(repository):
    repository.add(Requirement(
        "HLR-001", RequirementLevel.HLR, "Alert", "The system shall alert below 500 ft."
    ))
    repository.add(Requirement(
        "LLR-001", RequirementLevel.LLR, "Compare", "The monitor shall compare altitude.",
        parent_id="HLR-001",
    ))
    repository.add(Requirement(
        "LLR-002", RequirementLevel.LLR, "Watchdog", "The watchdog should reset the CPU.",
        parent_id="HLR-001",
    ))
    return repository


def test_every_requirement_is_reviewed_with_its_context(stored, conn, make_engine):
    engine = make_engine(ANSWER, ANSWER, ANSWER)
    history = ValidationHistory(conn)

    results = review_requirements(stored, RequirementValidator(engine), history)

    by_id = {r.requirement.id: r.report for r in results}
    assert "alert below 500 ft" in engine.calls[1]["prompt"]  # parent of LLR-001
    form = {f.criterion: f for f in by_id["LLR-002"].findings}["FORM"]
    assert form.status == "FALTA"  # 'should' instead of 'shall'
    assert by_id["LLR-002"].verdict == "NO_CUMPLE"
    assert by_id["HLR-001"].verdict == "CUMPLE_PARCIALMENTE_EVALUADO"
    assert history.history("LLR-002")[0].verdict == "NO_CUMPLE"
    assert set(history.latest()) == {"HLR-001", "LLR-001", "LLR-002"}


def test_a_failure_of_the_ai_does_not_stop_the_review(stored, make_engine, tmp_path):
    engine = make_engine("not json", ANSWER)

    results = review_requirements(stored, RequirementValidator(engine), ids=["HLR-001", "LLR-001"])

    assert results[0].report is None and "JSON" in results[0].error
    markdown = to_markdown(results)
    assert "| HLR-001 | HLR | ERROR |" in markdown
    assert "## LLR-001: Compare" in markdown
    assert "Tabla A-4 obj. 4" in markdown

    rows = list(csv.DictReader(export_csv(results, tmp_path / "report.csv").open()))
    assert rows[0]["verdict"] == "ERROR"
    assert {row["requirement_id"] for row in rows} == {"HLR-001", "LLR-001"}


def test_unknown_id_is_rejected(stored, make_engine):
    with pytest.raises(ReqsAsistantError):
        review_requirements(stored, RequirementValidator(make_engine()), ids=["HLR-999"])
