import pytest

from reqs_asistant.core.requirement_checks import check_requirement
from reqs_asistant.core.requirement_validator import RequirementValidator


def _rules(text, **kwargs):
    return {check.rule: check for check in check_requirement(text, **kwargs)}


def test_well_written_requirement_passes():
    text = "The system shall raise an alert within 2 s when altitude is below 500 ft."
    assert check_requirement(text) == []


def test_common_defects_are_found():
    rules = _rules("The display should update quickly and/or show the data if possible.")

    assert rules["NO_SHALL"].status == "FALTA"
    assert "should" in rules["NO_SHALL"].message
    assert "quickly" in rules["VAGUE_TERMS"].message
    assert "and/or" in rules["VAGUE_TERMS"].message
    assert rules["ESCAPE_CLAUSE"].criterion == "VERIFIABLE"


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("The FMS shall store the route and the FMS shall display it.", "MULTIPLE_SHALL"),
        ("The system shall respond within TBD ms.", "TBD"),
        ("The system shall respond within 5 when a key is pressed.", "MISSING_UNIT"),
        ("El sistema deberá responder rápidamente.", "VAGUE_TERMS"),
    ],
)
def test_single_defect(text, rule):
    assert rule in _rules(text)


def test_counts_are_not_missing_units():
    assert "MISSING_UNIT" not in _rules("The system shall retry up to 3 times.")
    assert "VAGUE_TERMS" not in _rules("The high-level function shall start in 2 s.")


def test_traceability_checks():
    text = "The module shall filter the input."
    assert "DERIVED_NO_RATIONALE" in _rules(text, derived=True)
    assert _rules(text, derived=True, rationale="Needed by the RTOS") == {}


def test_checks_raise_but_never_lower_the_ai_status(make_engine):
    answer = {
        "findings": [
            {"criterion": "FORM", "status": "CUMPLE", "why": "ok"},
            {"criterion": "UNAMBIGUOUS", "status": "FALTA", "why": "vago"},
            {"criterion": "ATOMIC", "status": "CUMPLE", "why": "uno"},
        ]
    }
    engine = make_engine(answer)

    report = RequirementValidator(engine).validate("The system should respond quickly.")

    findings = {f.criterion: f for f in report.findings}
    assert findings["FORM"].status == "FALTA"
    assert findings["FORM"].why.startswith("[Comprobación automática]")
    assert findings["UNAMBIGUOUS"].status == "FALTA"  # the worse status of the AI is kept
    assert findings["ATOMIC"].status == "CUMPLE"
    assert {c.rule for c in report.checks} == {"NO_SHALL", "VAGUE_TERMS"}
    assert "Automatic checks already found" in engine.calls[0]["prompt"]


def test_parent_and_rationale_are_given_to_the_reviewer(make_engine):
    engine = make_engine({"findings": [{"criterion": "PARENT", "status": "CUMPLE"}]})

    RequirementValidator(engine).validate(
        "The filter shall reject samples above 900 ft/s.",
        "LLR",
        parent_text="The system shall reject invalid altitude data.",
    )

    assert "reject invalid altitude data" in engine.calls[0]["prompt"]
    assert "Parent high-level requirement" in engine.calls[0]["prompt"]
