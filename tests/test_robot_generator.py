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
    assert content.splitlines().count("the altitude is ${value1:[-0-9.,]+} ft") == 1


def test_repeated_values_become_variables(matrix, tmp_path):
    steps = ("Given the altitude is 30,000 feet", 'When "AUTO" is selected')
    feature = Feature(
        "HLR-003",
        "Hold",
        "d",
        (
            Scenario("HLR-003-SC01", "A", (*steps, "Then the altitude is 30,000 feet")),
            Scenario("HLR-003-SC02", "B", (*steps, "Then the altitude is 500 feet")),
        ),
    )
    generator = RobotFrameworkGenerator(matrix, tmp_path)

    suite = generator.generate(feature).read_text(encoding="utf-8")

    assert "${FEET_VALUE}    30,000\n" in suite
    assert "${TEXT_VALUE}    AUTO\n" in suite
    assert "    Given the altitude is ${FEET_VALUE} feet\n" in suite
    assert '    When "${TEXT_VALUE}" is selected\n' in suite
    assert "    Then the altitude is 500 feet\n" in suite
    resource = generator.resource_path("HLR-003").read_text(encoding="utf-8")
    assert resource.splitlines().count("the altitude is ${value1:[-0-9.,]+} feet") == 1


def test_existing_literal_keywords_keep_their_values(matrix, tmp_path):
    generator = RobotFrameworkGenerator(matrix, tmp_path)
    resource = generator.resource_path("HLR-001")
    resource.write_text("*** Keywords ***\nthe altitude is 400 ft\n    No Operation\n", "utf-8")
    scenario = Scenario(
        "HLR-001-SC01", "A", ("Given the altitude is 400 ft", "Then the altitude is 400 ft")
    )

    suite = generator.generate(Feature("HLR-001", "t", "d", (scenario,)))

    assert "*** Variables ***" not in suite.read_text(encoding="utf-8")

