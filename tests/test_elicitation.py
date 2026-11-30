import pytest

from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.errors import ElicitationError
from reqs_asistant.models import LinkType, RequirementLevel

HLR_RESPONSE = {
    "requirements": [
        {
            "title": "Low altitude alert",
            "text": "The system shall raise an alert when altitude is below 500 ft.",
            "rationale": "Safety",
        },
        {"title": "", "text": "The system shall  log every alert."},
    ]
}


def test_elicit_hlr_stores_requirements(make_engine, repository, matrix):
    engine = make_engine(HLR_RESPONSE)
    module = RequirementElicitationModule(engine, repository, matrix)

    created = module.elicit("Pilots need a warning when flying too low; alerts must be logged.")

    assert [r.id for r in created] == ["HLR-001", "HLR-002"]
    assert repository.get("HLR-001").rationale == "Safety"
    assert created[1].text == "The system shall log every alert."
    assert created[1].title == "The system shall log every alert."
    assert created[0].source.startswith("Pilots need a warning")
    assert engine.calls[0]["json_mode"] is True


def test_elicit_llr_refines_parent_and_is_traced(make_engine, repository, matrix):
    llr_response = {"requirements": [{"title": "Threshold", "text": "The threshold shall be 500 ft AGL."}]}
    engine = make_engine(HLR_RESPONSE, llr_response)
    module = RequirementElicitationModule(engine, repository, matrix)
    module.elicit("Pilots need a low altitude warning.")

    [llr] = module.elicit("Radar altimeter sampled at 10 Hz.", level="LLR", parent_id="HLR-001")

    assert llr.id == "LLR-001"
    assert llr.parent_id == "HLR-001"
    assert matrix.targets("HLR-001", LinkType.REFINES) == ["LLR-001"]
    assert "below 500 ft" in engine.calls[1]["prompt"]


def test_llr_without_parent_is_rejected(make_engine, repository, matrix):
    module = RequirementElicitationModule(make_engine(), repository, matrix)
    with pytest.raises(ElicitationError):
        module.elicit("Design info", level=RequirementLevel.LLR)


def test_empty_input_is_rejected(make_engine, repository, matrix):
    module = RequirementElicitationModule(make_engine(), repository, matrix)
    with pytest.raises(ElicitationError):
        module.elicit("   ")


@pytest.mark.parametrize(
    "response",
    [
        "not json",
        {"requirements": []},
        {"requirements": [{"title": "no text"}]},
        {"requirements": [{"text": "The system shall work."}, {"title": "no text"}]},
    ],
)
def test_invalid_ai_answer_stores_nothing(make_engine, repository, matrix, response):
    module = RequirementElicitationModule(make_engine(response), repository, matrix)
    with pytest.raises(ElicitationError):
        module.elicit("Some stakeholder need")
    assert repository.list_all() == []


def test_elicit_keeps_formatted_fields(make_engine, repository, matrix, tmp_path):
    response = {
        "requirements": [
            {
                "text": "The system shall raise an alert.",
                "preconditions": ["The aircraft is  airborne", ""],
                "trigger": "Altitude drops below 500 ft",
                "postconditions": "The alert is active",
                "priority": "High",
            }
        ]
    }
    sandbox = SandboxManager(tmp_path)
    module = RequirementElicitationModule(make_engine(response), repository, matrix, sandbox)

    module.elicit("Pilots need a warning.")

    stored = repository.get("HLR-001")
    assert stored.preconditions == ("The aircraft is airborne",)
    assert stored.postconditions == ("The alert is active",)
    assert stored.trigger == "Altitude drops below 500 ft"
    assert stored.priority == "High"
    assert stored.acceptance_criteria == ()
