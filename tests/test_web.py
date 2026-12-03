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

def test_validate_reviews_without_storing(web, make_engine, monkeypatch):
    answer = {"findings": [{"criterion": "ATOMIC", "status": "CUMPLE", "why": "Uno solo"}]}
    monkeypatch.setattr(web.validator, "_engine", make_engine(answer))
    client = web.app.test_client()

    body = client.post("/validate", json={"text": "The system shall work."}).get_json()

    assert body["level"] == "HLR"
    assert "CUMPLE" in [finding["status"] for finding in body["findings"]]
    assert web.repository.list_all() == []
    assert client.post("/validate", json={"text": ""}).status_code == 400
    assert client.post("/validate", json={"text": "x", "level": "ABC"}).status_code == 400

def test_ask_answers_without_storing(web, make_engine, monkeypatch):
    monkeypatch.setattr(web.assistant, "_engine", make_engine("Cinco niveles."))
    client = web.app.test_client()

    body = client.post("/ask", json={"question": "¿Qué niveles de software hay?"}).get_json()

    assert body["answer"] == "Cinco niveles."
    assert body["sources"]
    assert web.repository.list_all() == []
    assert client.post("/ask", json={"question": ""}).status_code == 400

def test_kpis_endpoint(web, monkeypatch):
    monkeypatch.setattr(web, "settings", type(web.settings)())
    client = web.app.test_client()

    body = client.get("/api/kpis").get_json()

    assert body["source"] == "local"
    assert body["metrics"][0] == {"label": "Requirements", "count": 0, "total": None}
    assert client.get("/api/kpis?source=ea").status_code == 404
    assert client.get("/api/kpis?source=other").status_code == 400

def test_files_outside_sandbox_are_not_served(web, tmp_path):
    (tmp_path / "sandbox").mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    assert web.app.test_client().get("/api/files/../secret.txt").status_code == 404

def test_server_starts(web):
    # This test ensures that the Flask app is correctly initialized.
    # Since run_web_app() starts the server, we just check that web.app exists.
    assert hasattr(web, "app")
    assert web.app.test_client().get("/").status_code == 200
