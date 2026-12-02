import io
import json
import urllib.error
import urllib.request

import pytest

from reqs_asistant.ai.engine import OllamaEngine, extract_json
from reqs_asistant.errors import AIEngineError


@pytest.mark.parametrize(
    "raw",
    [
        '{"a": 1}',
        'Sure!\n```json\n{"a": 1}\n```',
        'Here you go: {"a": 1} hope it helps',
    ],
)
def test_extract_json_tolerates_wrapping(raw):
    assert extract_json(raw) == {"a": 1}


def test_extract_json_rejects_text_without_json():
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_ollama_engine_sends_a_deterministic_request(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return io.BytesIO(json.dumps({"response": "ok"}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    engine = OllamaEngine(model="gemma4:12b", base_url="http://ollama:11434/", timeout=5)

    assert engine.generate("hello", system="sys", json_mode=True) == "ok"
    assert captured["url"] == "http://ollama:11434/api/generate"
    assert captured["payload"] == {
        "model": "gemma4:12b",
        "prompt": "hello",
        "system": "sys",
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    assert captured["timeout"] == 5


@pytest.mark.parametrize(
    ("explanation", "expected"),
    [("Falta el nombre del sistema.", "Falta el nombre del sistema."), ("", "tampoco respondió")],
)
def test_ollama_engine_explains_empty_responses(monkeypatch, explanation, expected):
    answers = [{"response": "", "done_reason": "length"}, {"response": explanation}]
    payloads = []

    def fake_urlopen(request, timeout):
        payloads.append(json.loads(request.data))
        return io.BytesIO(json.dumps(answers[len(payloads) - 1]).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(AIEngineError) as error:
        OllamaEngine(model="gemma4:12b").generate("hello", json_mode=True)

    assert "empty response" in str(error.value)
    assert "done_reason=length" in str(error.value)
    assert expected in str(error.value)
    assert len(payloads) == 2
    assert "format" not in payloads[1]
    assert "hello" in payloads[1]["prompt"]


def test_ollama_engine_wraps_connection_errors(monkeypatch):
    def refuse(request, timeout):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    with pytest.raises(AIEngineError, match="Cannot reach Ollama"):
        OllamaEngine(model="gemma4:12b").generate("hello")
