import pytest

from reqs_asistant.cli import main
from reqs_asistant.models import Requirement, RequirementLevel
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository

SCENARIOS = {
    "scenarios": [
        {
            "name": "Alert",
            "steps": [
                "Given altitude is 400 ft",
                "When altitude is sampled",
                "Then an alert is raised",
            ],
        }
    ]
}


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("REQS_DB_PATH", str(tmp_path / "reqs.db"))
    monkeypatch.setenv("REQS_OUTPUT_DIR", str(tmp_path / "output"))


@pytest.fixture
def stored_requirement(tmp_path):
    connection = connect(tmp_path / "reqs.db")
    RequirementRepository(connection).add(
        Requirement(
            "HLR-001",
            RequirementLevel.HLR,
            "Low altitude alert",
            "The system shall alert below 500 ft.",
        )
    )
    connection.close()


def run_cli(monkeypatch, engine, *args):
    monkeypatch.setattr("sys.argv", ["reqs-asistant", *args])
    return main(engine=engine)


def test_generates_tests_and_reuses_the_feature(
    make_engine, stored_requirement, monkeypatch, tmp_path, capsys
):
    engine = make_engine(SCENARIOS)
    features = tmp_path / "output" / "features"

    assert run_cli(monkeypatch, engine, "--ids", "HLR-001") == 0
    assert (features / "HLR-001.feature").exists()
    suite = (features / "robot" / "HLR-001.robot").read_text(encoding="utf-8")
    assert "HLR-001-SC01" in suite
    assert "HLR-001: Robot Framework tests generated at" in capsys.readouterr().out

    # The second time the feature file is reused: the fake engine has no more answers.
    assert run_cli(monkeypatch, engine, "--ids", "HLR-001") == 0
    assert len(engine.calls) == 1


def test_unknown_requirement_stops_before_generating(
    make_engine, stored_requirement, monkeypatch, tmp_path, capsys
):
    engine = make_engine()

    assert run_cli(monkeypatch, engine, "--ids", "HLR-001", "HLR-999") == 2
    assert "Unknown requirement HLR-999" in capsys.readouterr().err
    assert not engine.calls
    assert not (tmp_path / "output" / "features").exists()


def test_ids_are_required(make_engine, monkeypatch, capsys):
    with pytest.raises(SystemExit) as error:
        run_cli(monkeypatch, make_engine())

    assert error.value.code == 2
    assert "--ids argument is required" in capsys.readouterr().err


def test_validate_writes_report_and_fails_on_non_compliance(
    stored_requirement, make_engine, monkeypatch, tmp_path, capsys
):
    report = tmp_path / "out" / "report.md"
    monkeypatch.setattr("sys.argv", ["reqs-asistant", "--validate", "--report", str(report)])
    answer = {"findings": [{"criterion": "VERIFIABLE", "status": "FALTA", "why": "no"}]}

    assert main(make_engine(answer)) == 1

    assert "HLR-001: NO_CUMPLE" in capsys.readouterr().out
    assert report.is_file() and report.with_suffix(".csv").is_file()
