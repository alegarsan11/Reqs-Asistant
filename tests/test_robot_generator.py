from reqs_asistant.core.robot_generator import (
    RobotFrameworkGenerator,
    render_suite,
    robot_test_id,
)
from reqs_asistant.models import Feature, LinkType, Scenario

FEATURE = Feature(
    requirement_id="HLR-001",
    title="Low altitude alert",
    description="The system shall raise an alert when altitude is below 500 ft.",
    scenarios=(
        Scenario(
            "HLR-001-SC01",
            "Alert below threshold",
            (
                "Given the altitude is 400 ft",
                "When the altitude is sampled",
                "Then a low altitude alert is raised",
            ),
        ),
        Scenario(
            "HLR-001-SC02",
            "No alert above threshold",
            (
                "Given the altitude is 600 ft",
                "When the altitude is sampled",
                "Then no alert is raised",
            ),
        ),
    ),
)


def test_render_suite_maps_scenarios_to_tagged_test_cases():
    content = render_suite(FEATURE, "HLR-001.resource")

    assert "Resource    HLR-001.resource\n" in content
    assert "*** Test Cases ***\nTC-HLR-001-SC01 Alert below threshold\n" in content
    assert "    [Tags]    HLR-001    HLR-001-SC01    TC-HLR-001-SC01\n" in content
    assert "    Given the altitude is 400 ft\n" in content
    assert "*** Keywords ***" not in content


def test_render_suite_neutralises_robot_syntax():
    feature = Feature(
        "HLR-002",
        "Syntax",
        "d",
        (
            Scenario(
                "HLR-002-SC01",
                "Vars",
                (
                    "Given the value ${x} is set",
                    "When the C:\\temp   path is read",
                    "Then # alert is shown",
                ),
            ),
        ),
    )
    content = render_suite(feature, "HLR-002.resource")

    assert "${" not in content
    assert "\\" not in content
    assert "    Given the value $(x) is set\n" in content
    assert "    When the C:/temp path is read\n" in content
    assert "    Then alert is shown\n" in content


def test_generate_writes_suite_and_traces_tests(matrix, tmp_path):
    generator = RobotFrameworkGenerator(matrix, tmp_path)

    path = generator.generate(FEATURE)

    assert path == tmp_path / "HLR-001.robot"
    assert path.read_text(encoding="utf-8") == render_suite(FEATURE, "HLR-001.resource")
    assert matrix.targets("HLR-001-SC01", LinkType.IMPLEMENTED_BY) == [robot_test_id("HLR-001-SC01")]


def test_resource_has_one_pending_stub_per_step(matrix, tmp_path):
    generator = RobotFrameworkGenerator(matrix, tmp_path)

    generator.generate(FEATURE)
    generator.generate(FEATURE)

    lines = generator.resource_path("HLR-001").read_text(encoding="utf-8").splitlines()
    assert lines.count("the altitude is sampled") == 1  # shared by both scenarios
    assert "    Skip    Pending implementation: a low altitude alert is raised" in lines


def test_regeneration_keeps_implemented_keywords(matrix, tmp_path):
    generator = RobotFrameworkGenerator(matrix, tmp_path)
    resource = generator.resource_path("HLR-001")
    implemented = "*** Keywords ***\nThe altitude is sampled\n    No Operation\n"
    resource.write_text(implemented, encoding="utf-8")

    generator.generate(FEATURE)

    content = resource.read_text(encoding="utf-8")
    assert content.startswith(implemented)
    assert "Pending implementation: the altitude is sampled" not in content
    assert content.splitlines().count("the altitude is 400 ft") == 1
