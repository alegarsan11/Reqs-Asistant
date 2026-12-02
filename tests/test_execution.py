import pytest

from reqs_asistant.core.robot_generator import RobotFrameworkGenerator
from reqs_asistant.errors import ExecutionError
from reqs_asistant.execution.runner import TestExecutionEngine
from reqs_asistant.models import (
    Feature,
    LinkType,
    Requirement,
    RequirementLevel,
    Scenario,
    TraceStatus,
)

MANUAL_SUITE = """\
*** Test Cases ***
Passing check
    [Tags]    TC-HLR-001-SC01
    Should Be Equal    ${1}    ${1}

Failing check
    [Tags]    TC-HLR-001-SC02
    Fail    Altitude alert not raised

Untraced check
    No Operation
"""


@pytest.fixture
def hlr(repository):
    return repository.add(
        Requirement(
            id="HLR-001",
            level=RequirementLevel.HLR,
            title="Low altitude alert",
            text="The system shall raise an alert when altitude is below 500 ft.",
        )
    )


def test_results_are_recorded_in_the_matrix(matrix, hlr, tmp_path):
    suite = tmp_path / "manual.robot"
    suite.write_text(MANUAL_SUITE, encoding="utf-8")
    for scenario_id in ("HLR-001-SC01", "HLR-001-SC02"):
        matrix.link("HLR-001", scenario_id, LinkType.VERIFIED_BY)
        matrix.link(scenario_id, f"TC-{scenario_id}", LinkType.IMPLEMENTED_BY)

    records = TestExecutionEngine(matrix, tmp_path / "results").run([suite])

    assert {(r.test_id, r.status) for r in records} == {
        ("TC-HLR-001-SC01", "PASS"),
        ("TC-HLR-001-SC02", "FAIL"),
    }
    assert next(r for r in records if r.status == "FAIL").message == "Altitude alert not raised"
    assert matrix.latest_status("TC-HLR-001-SC01") == "PASS"
    assert matrix.rows()[0].status == TraceStatus.FAIL
    assert (tmp_path / "results" / "output.xml").exists()


def test_generated_stub_suite_runs_as_pending(matrix, hlr, tmp_path):
    feature = Feature(
        "HLR-001",
        hlr.title,
        hlr.text,
        (
            Scenario(
                "HLR-001-SC01",
                "Alert",
                (
                    "Given the altitude is 400 ft",
                    "When the altitude is sampled",
                    "Then an alert is raised",
                ),
            ),
        ),
    )
    matrix.link("HLR-001", "HLR-001-SC01", LinkType.VERIFIED_BY)
    suite = RobotFrameworkGenerator(matrix, tmp_path / "robot").generate(feature)

    records = TestExecutionEngine(matrix, tmp_path / "results").run([suite])

    assert [(r.test_id, r.status) for r in records] == [("TC-HLR-001-SC01", "SKIP")]
    assert matrix.rows()[0].status == TraceStatus.PENDING


def test_suite_with_variables_matches_its_keywords(matrix, hlr, tmp_path):
    steps = ("Given the altitude is 30,000 feet", 'When "AUTO" is selected')
    scenario = Scenario(
        "HLR-001-SC01", "Hold", (*steps, *steps, "Then the altitude is 30,000 feet")
    )
    feature = Feature("HLR-001", hlr.title, hlr.text, (scenario,))
    matrix.link("HLR-001", "HLR-001-SC01", LinkType.VERIFIED_BY)
    suite = RobotFrameworkGenerator(matrix, tmp_path / "robot").generate(feature)

    records = TestExecutionEngine(matrix, tmp_path / "results").run([suite])

    assert [(r.test_id, r.status) for r in records] == [("TC-HLR-001-SC01", "SKIP")]
    assert "Pending implementation" in records[0].message


def test_missing_suite_is_reported(matrix, tmp_path):
    with pytest.raises(ExecutionError):
        TestExecutionEngine(matrix, tmp_path).run([tmp_path / "missing.robot"])
