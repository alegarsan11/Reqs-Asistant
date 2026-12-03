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
    assert findings["VERIFIABLE"].reference == "DO-178C §6.3.1.d · Tabla A-3 obj. 4"
    assert findings["ATOMIC"].status == "NO_EVALUABLE"
    assert report.proposed_text.endswith("<TBD: time>.")
    assert "respond quickly" in engine.calls[0]["prompt"]
    assert report.verdict == "NO_CUMPLE"
    # The review clauses of the standard are given to the model as context.
    assert any("6.3.1" in source for source in report.sources)
    assert "Excerpts of DO-178C" in engine.calls[0]["prompt"]


def test_llr_uses_its_own_section(make_engine):
    report = RequirementValidator(make_engine(ANSWER)).validate("It shall respond.", "LLR")

    references = {finding.criterion: finding.reference for finding in report.findings}
    assert references["VERIFIABLE"] == "DO-178C §6.3.2.d · Tabla A-4 obj. 4"
    assert references["ROBUSTNESS"] == "DO-178C §6.4.2.2 · Tabla A-6 obj. 4"


def test_local_copy_of_the_standard_is_used(make_engine, tmp_path):
    copy = tmp_path / "do-178c.txt"
    copy.write_text("6.3.2 Reviews and Analyses of Low-Level Requirements\nverifiable", "utf-8")
    engine = make_engine(ANSWER)

    report = RequirementValidator(engine, copy).validate("It shall respond.", "LLR")

    assert any(source.startswith("Copia local") for source in report.sources)
    assert "Reviews and Analyses of Low-Level" in engine.calls[0]["prompt"]


@pytest.mark.parametrize("answer", ["not json", {}, {"findings": []}])
def test_invalid_answer_is_rejected(make_engine, answer):
    with pytest.raises(ValidationError):
        RequirementValidator(make_engine(answer)).validate("The system shall work.")


def test_empty_text_does_not_call_the_engine(make_engine):
    engine = make_engine()

    with pytest.raises(ValidationError):
        RequirementValidator(engine).validate("   ")
    assert engine.calls == []
