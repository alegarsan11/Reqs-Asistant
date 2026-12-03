import pytest

from reqs_asistant.models import (
    ArtifactKind,
    ExecutionRecord,
    LinkType,
    Requirement,
    RequirementLevel,
    TraceStatus,
)


def _add(repository, requirement_id, level=RequirementLevel.HLR, parent_id=None):
    return repository.add(
        Requirement(
            id=requirement_id,
            level=level,
            title=f"Title {requirement_id}",
            text="The system shall do it.",
            parent_id=parent_id,
        )
    )


def _verify(matrix, requirement_id, *statuses):
    for number, status in enumerate(statuses, start=1):
        scenario_id = f"{requirement_id}-SC{number:02d}"
        test_id = f"TC-{scenario_id}"
        matrix.link(requirement_id, scenario_id, LinkType.VERIFIED_BY)
        matrix.link(scenario_id, test_id, LinkType.IMPLEMENTED_BY)
        if status:
            matrix.record_result(ExecutionRecord(test_id, status))


def test_requirement_without_tests_is_not_covered(repository, matrix):
    _add(repository, "HLR-001")

    [row] = matrix.rows()

    assert row.status == TraceStatus.NOT_COVERED
    assert row.tests == ()
    assert [r.requirement_id for r in matrix.compliance_gaps()] == ["HLR-001"]


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        (("PASS", "PASS"), TraceStatus.PASS),
        (("PASS", "FAIL"), TraceStatus.FAIL),
        (("PASS", "SKIP"), TraceStatus.PENDING),
        (("PASS", None), TraceStatus.PENDING),
    ],
)
def test_status_aggregates_latest_results(repository, matrix, statuses, expected):
    _add(repository, "HLR-001")
    _verify(matrix, "HLR-001", *statuses)

    assert matrix.rows()[0].status == expected


def test_latest_result_wins(repository, matrix):
    _add(repository, "HLR-001")
    _verify(matrix, "HLR-001", "FAIL")

    matrix.record_result(ExecutionRecord("TC-HLR-001-SC01", "PASS"))

    assert matrix.rows()[0].status == TraceStatus.PASS
    assert matrix.compliance_gaps() == []


def test_uncovered_llr_is_not_a_dal_d_gap(repository, matrix):
    _add(repository, "HLR-001")
    _add(repository, "LLR-001", RequirementLevel.LLR, "HLR-001")
    _verify(matrix, "HLR-001", "PASS")

    rows = {row.requirement_id: row for row in matrix.rows()}

    assert rows["LLR-001"].parent_id == "HLR-001"
    assert rows["LLR-001"].status == TraceStatus.NOT_COVERED
    assert matrix.compliance_gaps() == []


def test_markdown_and_csv_exports(repository, matrix, tmp_path):
    _add(repository, "HLR-001")
    _verify(matrix, "HLR-001", "PASS")

    markdown = matrix.to_markdown()
    path = matrix.export_csv(tmp_path / "trace.csv")

    assert (
        "| HLR-001 | HLR |  | Title HLR-001 | HLR-001-SC01 | TC-HLR-001-SC01 | PASS |" in markdown
    )
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "requirement,level,parent,title,scenarios,robot_tests,status"
    assert lines[1] == "HLR-001,HLR,,Title HLR-001,HLR-001-SC01,TC-HLR-001-SC01,PASS"


def test_verification_gaps_follow_annex_a(repository, matrix):
    _add(repository, "HLR-001")
    _add(repository, "HLR-002")
    _add(repository, "LLR-001", RequirementLevel.LLR, "HLR-001")
    _verify(matrix, "HLR-002", "FAIL", "PASS")
    matrix.register_artifact("HLR-002-SC02", ArtifactKind.SCENARIO, name="Invalid altitude")
    _verify(matrix, "LLR-001", "PASS")

    gaps = {(gap.requirement_id, gap.objective) for gap in matrix.verification_gaps()}

    assert ("HLR-001", "§6.4.4 · Tabla A-7 obj. 3") in gaps
    assert ("HLR-002", "§6.4.5 · Tabla A-7 obj. 2") in gaps
    assert not any(req == "HLR-002" and "A-6" in obj for req, obj in gaps)
    assert ("LLR-001", "§6.4.2.2 · Tabla A-6 obj. 4") in gaps
