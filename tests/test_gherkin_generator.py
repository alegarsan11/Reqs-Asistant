import pytest

from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.errors import GherkinGenerationError
from reqs_asistant.models import LinkType, Requirement, RequirementLevel

GHERKIN_RESPONSE = {
    "scenarios": [
        {
            "name": "Alert below threshold",
            "steps": [
                "Given the aircraft altitude is 400 ft",
                "When the altitude is sampled",
                "Then a low altitude alert is raised",
            ],
        },
        {
            "name": "No alert above threshold",
            "steps": [
                "Given the aircraft altitude is 600 ft",
                "When the altitude is sampled",
                "Then no alert is raised",
                "And the alert log stays empty",
            ],
        },
    ]
}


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


def test_generate_writes_feature_and_traces_scenarios(make_engine, matrix, hlr, tmp_path):
    generator = GherkinGenerator(make_engine(GHERKIN_RESPONSE), matrix, tmp_path)

    feature = generator.generate(hlr)

    assert [s.id for s in feature.scenarios] == ["HLR-001-SC01", "HLR-001-SC02"]
    text = generator.feature_path("HLR-001").read_text(encoding="utf-8")
    assert text.startswith("@HLR-001\nFeature: HLR-001 Low altitude alert\n")
    assert "  @HLR-001-SC02\n  Scenario: No alert above threshold\n" in text
    assert "    And the alert log stays empty\n" in text
    assert matrix.targets("HLR-001", LinkType.VERIFIED_BY) == ["HLR-001-SC01", "HLR-001-SC02"]


def test_regeneration_replaces_previous_scenarios(make_engine, matrix, hlr, tmp_path):
    single = {"scenarios": [GHERKIN_RESPONSE["scenarios"][0]]}
    generator = GherkinGenerator(make_engine(GHERKIN_RESPONSE, single), matrix, tmp_path)

    generator.generate(hlr)
    generator.generate(hlr)

    assert matrix.targets("HLR-001", LinkType.VERIFIED_BY) == ["HLR-001-SC01"]


@pytest.mark.parametrize(
    "steps",
    [
        ["Given x", "When y"],  # no Then
        ["And x", "When y", "Then z"],  # starts with And
        ["Given x", "Check y", "Then z"],  # unknown keyword
        ["Given", "When y", "Then z"],  # keyword without text
    ],
)
def test_invalid_scenarios_are_rejected(make_engine, matrix, hlr, tmp_path, steps):
    response = {"scenarios": [{"name": "bad", "steps": steps}]}
    generator = GherkinGenerator(make_engine(response), matrix, tmp_path)

    with pytest.raises(GherkinGenerationError):
        generator.generate(hlr)
    assert not generator.feature_path("HLR-001").exists()
