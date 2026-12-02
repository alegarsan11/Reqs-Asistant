import pytest

from reqs_asistant.core.gherkin_generator import parse_feature
from reqs_asistant.core.project_scaffolder import (
    ProjectScaffolder,
    parse_variables,
    step_template,
)
from reqs_asistant.errors import ScaffoldError
from reqs_asistant.execution.runner import TestExecutionEngine
from reqs_asistant.models import Feature, Requirement, RequirementLevel, Scenario

FEATURE = Feature(
    "HLR-001",
    "Low altitude alert",
    "The system shall alert below 500 ft.",
    (
        Scenario(
            "HLR-001-SC01",
            "Alert",
            ("Given the altitude is 400 ft", 'Then the message "LOW" is shown'),
        ),
        Scenario(
            "HLR-001-SC02",
            "No alert",
            ("Given the altitude is 600 ft", 'Then the message "OK" is shown'),
        ),
    ),
)


def test_literals_become_arguments():
    assert step_template("Given the altitude is 400 ft") == (
        "the altitude is ${value1:[-0-9.]+} ft",
        1,
    )
    assert step_template('Then "LOW" is shown') == ('"${value1}" is shown', 1)


def test_feature_file_round_trip():
    requirement = Requirement(
        id="HLR-001",
        level=RequirementLevel.HLR,
        title=FEATURE.title,
        text=FEATURE.description,
    )

    assert parse_feature(requirement, FEATURE.to_gherkin()) == FEATURE


def test_scaffold_shares_steps_and_keeps_engineer_code(matrix, tmp_path):
    scaffolder = ProjectScaffolder(matrix, tmp_path / "altimeter_keep")
    scaffolder.generate(FEATURE, {"MAX_ALTITUDE": "500"}, server=True)
    steps = scaffolder.resource_path("HLR-001")
    assert steps.read_text(encoding="utf-8").count("@keyword(") == 2

    edited = steps.read_text(encoding="utf-8") + "\n# engineer code\n"
    steps.write_text(edited, encoding="utf-8")
    scaffolder.generate(FEATURE)

    assert steps.read_text(encoding="utf-8") == edited
    root = tmp_path / "altimeter_keep" / "altimeter_keep"
    assert "MAX_ALTITUDE: str = '500'" in (root / "config.py").read_text(encoding="utf-8")
    assert (root / "server.py").exists()


def test_new_variable_is_not_silently_ignored(matrix, tmp_path):
    scaffolder = ProjectScaffolder(matrix, tmp_path / "altimeter_vars")
    scaffolder.generate(FEATURE)

    with pytest.raises(ScaffoldError, match="LIMIT"):
        scaffolder.generate(FEATURE, {"LIMIT": "1"})


def test_scaffolded_suite_runs_as_pending(matrix, tmp_path):
    scaffolder = ProjectScaffolder(matrix, tmp_path / "altimeter_run")
    suite = scaffolder.generate(FEATURE)

    records = TestExecutionEngine(matrix, tmp_path / "results").run(
        [suite], pythonpath=tmp_path / "altimeter_run"
    )

    assert [record.status for record in records] == ["SKIP", "SKIP"]
    assert all("Pending implementation" in record.message for record in records)


@pytest.mark.parametrize("name", ["json", "My-App", "class", "robot"])
def test_invalid_project_names_are_rejected(matrix, tmp_path, name):
    with pytest.raises(ScaffoldError):
        ProjectScaffolder(matrix, tmp_path / name)


def test_invalid_variables_are_rejected():
    assert parse_variables(["URL=http://x?a=b"]) == {"URL": "http://x?a=b"}
    with pytest.raises(ScaffoldError):
        parse_variables(["lower=1"])
