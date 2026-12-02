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

    assert not list(tmp_path.rglob("*.robot"))  # tests are only generated on request
