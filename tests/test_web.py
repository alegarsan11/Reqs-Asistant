import importlib
import sys

import pytest


@pytest.fixture
def web(monkeypatch, tmp_path):
    monkeypatch.setenv("REQS_DB_PATH", str(tmp_path / "reqs.db"))
    monkeypatch.delitem(sys.modules, "reqs_asistant.web", raising=False)
    module = importlib.import_module("reqs_asistant.web")
    monkeypatch.setattr(module.sandbox, "base_dir", tmp_path / "sandbox")
    yield module
    module.conn.close()

def test_chat_returns_requirements_and_files_are_viewable(web, make_engine, monkeypatch):
    response = {"requirements": [{"text": "The system shall work.", "preconditions": ["Powered"]}]}
    intent = {"wants_tests": False, "need_text": ""}
    monkeypatch.setattr(web.module, "_engine", make_engine(intent, response))
    client = web.app.test_client()

    assert client.get("/api/files").get_json() == {"files": []}
    body = client.post("/chat", json={"message": "It must work"}).get_json()

    assert body["requirements"][0]["preconditions"] == ["Powered"]
    names = [f["name"] for f in client.get("/api/files").get_json()["files"]]
    assert names == ["requirements.md"]
    assert "Powered" in client.get("/api/files/requirements.md").get_json()["content"]

def test_files_outside_sandbox_are_not_served(web, tmp_path):
    (tmp_path / "sandbox").mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    assert web.app.test_client().get("/api/files/../secret.txt").status_code == 404

def test_server_starts(web):
    # This test ensures that the Flask app is correctly initialized.
    # Since run_web_app() starts the server, we just check that web.app exists.
    assert hasattr(web, "app")
    assert web.app.test_client().get("/").status_code == 200
