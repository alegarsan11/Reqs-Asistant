import pytest

from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.core.robot_request import parse_request
from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.errors import ElicitationError

REQUIREMENTS = {"requirements": [{"text": "The system shall alert.", "trigger": "Low altitude"}]}
SCENARIOS = {
    "scenarios": [{"name": "Alert", "steps": ["Given power", "When low", "Then alert"]}],
    "libraries": [{"name": "SerialLibrary", "reason": "Sensor link"}, {"name": "MadeUp"}],
}


NO_TESTS = {"wants_tests": False, "need_text": ""}
ONLY_TESTS = {"wants_tests": True, "need_text": ""}


def test_intent_comes_from_the_model(make_engine):
    engine = make_engine(ONLY_TESTS)

    request = parse_request(engine, "¿Me preparas la verificación de hlr-002?")

    assert request.requested
    assert request.need_text == ""
    assert request.ids == ("HLR-002",)
    assert "verificación de hlr-002" in engine.calls[0]["prompt"]


@pytest.mark.parametrize(
    "answer",
    ["not json", {}, {"wants_tests": "yes"}, {"wants_tests": True, "need_text": "Invented need"}],
)
def test_invalid_intent_answer_is_rejected(make_engine, answer):
    with pytest.raises(ElicitationError):
        parse_request(make_engine(answer), "Genera las pruebas")


def test_tests_are_generated_only_on_request(make_engine, repository, matrix, tmp_path):
    engine = make_engine(NO_TESTS, REQUIREMENTS, ONLY_TESTS, SCENARIOS, ONLY_TESTS)
    module = RequirementElicitationModule(engine, repository, matrix, SandboxManager(tmp_path))

    assert module.handle("Pilots need a warning.").suites == ()
    assert not list(tmp_path.rglob("*.robot"))

    outcome = module.handle("Genera las pruebas robot para HLR-001")

    assert outcome.suites == (tmp_path / "robot" / "HLR-001.robot",)
    assert [r.id for r in repository.list_all()] == ["HLR-001"]
    assert "Trigger: Low altitude" in engine.calls[3]["prompt"]
    proposal = (tmp_path / "robot" / "HLR-001.libs.md").read_text(encoding="utf-8")
    assert "robotframework-seriallibrary" in proposal
    assert "MadeUp" not in proposal

    module.handle("Genera las pruebas")  # reuses the feature file, keeping the proposal
    assert (tmp_path / "robot" / "HLR-001.libs.md").exists()


def test_need_and_request_in_one_message(make_engine, repository, matrix, tmp_path):
    both = {"wants_tests": True, "need_text": "Pilots need a warning."}
    engine = make_engine(both, REQUIREMENTS, SCENARIOS)
    module = RequirementElicitationModule(engine, repository, matrix, SandboxManager(tmp_path))

    outcome = module.handle("Pilots need a warning. Genera las pruebas.")

    assert len(outcome.requirements) == 1
    assert len(outcome.suites) == 1


def test_request_without_requirements_is_rejected(make_engine, repository, matrix, tmp_path):
    module = RequirementElicitationModule(
        make_engine(ONLY_TESTS), repository, matrix, SandboxManager(tmp_path)
    )

    with pytest.raises(ElicitationError):
        module.handle("Genera las pruebas")


def test_cli_reports_unknown_requirement(monkeypatch, tmp_path, capsys):
    from reqs_asistant.cli import main

    monkeypatch.setenv("REQS_DB_PATH", str(tmp_path / "reqs.db"))
    monkeypatch.setattr("sys.argv", ["reqs-asistant", "--ids", "HLR-999"])

    assert main(engine=make_unused_engine()) == 2
    assert "Unknown requirement HLR-999" in capsys.readouterr().err


def make_unused_engine():
    return object()
