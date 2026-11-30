import pytest

from reqs_asistant.cli import main


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("REQS_DB_PATH", str(tmp_path / "reqs.db"))
    monkeypatch.setenv("REQS_OUTPUT_DIR", str(tmp_path / "output"))


def test_full_workflow(make_engine, tmp_path, capsys):
    needs = tmp_path / "needs.txt"
    needs.write_text("Pilots need a low altitude warning.", encoding="utf-8")
    engine = make_engine(
        {"requirements": [{"title": "Low altitude alert", "text": "The system shall alert below 500 ft."}]},
        {
            "scenarios": [
                {
                    "name": "Alert",
                    "steps": ["Given altitude is 400 ft", "When altitude is sampled", "Then an alert is raised"],
                }
            ]
        },
    )

    assert main(["elicit", str(needs)], engine=engine) == 0
    assert main(["generate", "HLR-001"], engine=engine) == 0
    assert (tmp_path / "output" / "features" / "HLR-001.feature").exists()
    assert (tmp_path / "output" / "robot" / "HLR-001.robot").exists()
    assert main(["run"]) == 0  # stubs are skipped, not failed
    capsys.readouterr()

    assert main(["trace", "--strict"]) == 1  # HLR-001 is still PENDING
    out = capsys.readouterr().out
    assert "| HLR-001 | HLR |" in out
    assert "PENDING" in out
    assert "1 HLR not verified" in out


def test_unknown_requirement_is_reported(capsys):
    assert main(["generate", "HLR-999"], engine=object()) == 2
    assert "Unknown requirement HLR-999" in capsys.readouterr().err
