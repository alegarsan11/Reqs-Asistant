from robot.api import TestSuite

from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.models import Requirement, RequirementLevel


def test_generated_files_include_formatted_fields(tmp_path):
    requirement = Requirement(
        id="HLR-001",
        level=RequirementLevel.HLR,
        title="Alert",
        text="The system shall show ${altitude}.",
        preconditions=("The aircraft is airborne",),
        acceptance_criteria=("Alert within 1 s",),
    )

    SandboxManager(tmp_path).generate_files([requirement])

    markdown = (tmp_path / "requirements.md").read_text(encoding="utf-8")
    assert "## HLR-001: Alert" in markdown
    assert "### Preconditions\n\n- The aircraft is airborne" in markdown
    assert "### Postconditions" not in markdown

    suite = TestSuite.from_file_system(tmp_path / "requirements.robot")
    [case] = suite.tests
    assert case.name == "HLR-001 Alert"
    assert "Precondition: The aircraft is airborne" in case.doc
    assert [step.name for step in case.body] == ["Skip"]
