import pytest

from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.models import LinkType, Requirement, RequirementLevel


@pytest.fixture
def hlr(repository):
    return repository.add(
        Requirement("HLR-001", RequirementLevel.HLR, "Request", "The system shall answer.")
    )

def test_generate_tests_creates_robot_files(make_engine, matrix, hlr, tmp_path):
    # Use a mock/simple response for Gherkin
    response = {
        "scenarios": [
            {
                "name": "Simple Scenario",
                "steps": [
                    "Given the system is ready",
                    "When the user submits a request",
                    "Then the response is success",
                ],
            }
        ]
    }
    
    generator = GherkinGenerator(make_engine(response), matrix, tmp_path)
    
    # Generate the Gherkin feature first
    generator.generate(hlr)
    
    # Generate the Robot tests
    robot_path = generator.generate_tests(hlr)
    
    # Check if files were created
    assert robot_path.exists()
    assert "robot" in str(robot_path)
    
    # requirement -> scenario -> Robot test case
    assert matrix.targets("HLR-001", LinkType.VERIFIED_BY) == ["HLR-001-SC01"]
    assert matrix.targets("HLR-001-SC01", LinkType.IMPLEMENTED_BY) == ["TC-HLR-001-SC01"]
