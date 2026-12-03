import pytest

from reqs_asistant.core.requirement_validator import CRITERIA, RequirementValidator
from reqs_asistant.errors import ValidationError

ANSWER = {
    "findings": [
        {
            "criterion": "VERIFIABLE",
            "status": "falta",
            "why": "'quickly' no es medible",
            "suggestion": "Indicar el tiempo máximo",
        }
    ],
    "proposed_text": "The system shall respond within <TBD: time>.",
}


def test_report_covers_every_criterion(make_engine):
    engine = make_engine(ANSWER)

    report = RequirementValidator(engine).validate("The system shall respond quickly.")

    findings = {finding.criterion: finding for finding in report.findings}
    assert len(findings) == len(CRITERIA)
    assert findings["VERIFIABLE"].status == "FALTA"
    assert findings["VERIFIABLE"].reference == "DO-178C §6.3.1.d"
    assert findings["ATOMIC"].status == "NO_EVALUABLE"
    assert report.proposed_text.endswith("<TBD: time>.")
    assert "respond quickly" in engine.calls[0]["prompt"]


def test_llr_uses_its_own_section(make_engine):
    report = RequirementValidator(make_engine(ANSWER)).validate("It shall respond.", "LLR")

    references = {finding.criterion: finding.reference for finding in report.findings}
    assert references["VERIFIABLE"] == "DO-178C §6.3.2.d"
    assert references["ROBUSTNESS"] == "DO-178C §6.4.2.2"


@pytest.mark.parametrize("answer", ["not json", {}, {"findings": []}])
def test_invalid_answer_is_rejected(make_engine, answer):
    with pytest.raises(ValidationError):
        RequirementValidator(make_engine(answer)).validate("The system shall work.")


def test_empty_text_does_not_call_the_engine(make_engine):
    engine = make_engine()

    with pytest.raises(ValidationError):
        RequirementValidator(engine).validate("   ")
    assert engine.calls == []
