"""AI Engine: Gemma 4 served locally by Ollama."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Protocol

from reqs_asistant.errors import AIEngineError


class AIEngine(Protocol):
    """Anything able to turn a prompt into text (Gemma via Ollama, or a fake in tests)."""

    def generate(self, prompt: str, *, system: str | None = None, json_mode: bool = False) -> str:
        ...


class OllamaEngine:
    """Gemma 4 served by a local Ollama instance (https://ollama.com) through its REST API."""

    def __init__(
        self, model: str, base_url: str = "http://localhost:11434", timeout: float = 300.0
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise AIEngineError(
                f"Ollama answered HTTP {exc.code} for model {self.model!r}: {detail}"
            ) from exc
        except OSError as exc:
            raise AIEngineError(
                f"Cannot reach Ollama at {self.base_url} ({exc}). Is 'ollama serve' running?"
            ) from exc
        except json.JSONDecodeError as exc:
            raise AIEngineError(f"Ollama returned a non-JSON body: {exc}") from exc
        if not isinstance(body, dict) or "response" not in body:
            raise AIEngineError(f"Unexpected Ollama response structure: {body!r}")
        return body

    def _diagnose(self, prompt: str, system: str | None, body: dict[str, Any]) -> str:
        """Explain an empty answer: what Ollama reports, plus what the model says is missing."""
        if body.get("done_reason") == "length":
            cause = "Se alcanzó el límite de tokens o de contexto antes de terminar la respuesta."
        elif str(body.get("thinking") or "").strip():
            cause = "El modelo razonó pero no escribió ninguna respuesta final."
        else:
            cause = "Los datos de Ollama no permiten determinar la causa."
        facts = (
            f"done_reason={body.get('done_reason', '?')}, "
            f"tokens de entrada={body.get('prompt_eval_count', '?')}, "
            f"tokens de salida={body.get('eval_count', '?')}"
        )
        question = (
            "You returned an empty answer to the request below. Do not perform the request. "
            "Explain briefly, in Spanish, what prevents you from answering it and what "
            "information is missing.\n\n"
            f"Instructions you had:\n{system or '(none)'}\n\n"
            f"Request:\n{prompt}"
        )
        try:
            answer = self._post(
                {
                    "model": self.model,
                    "prompt": question,
                    "stream": False,
                    "think": False,
                    "options": {"temperature": 0},
                }
            )
            explanation = str(answer["response"]).strip() or "tampoco respondió."
        except AIEngineError as exc:
            explanation = f"no se pudo consultar ({exc})."
        return f"{cause} [{facts}] Explicación del modelo (orientativa): {explanation}"

    def generate(self, prompt: str, *, system: str | None = None, json_mode: bool = False) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            # Temperature 0: same input -> same output, needed for reproducible DO-178C evidence.
            "options": {"temperature": 0},
        }
        if system:
            payload["system"] = system
        if json_mode:
            payload["format"] = "json"
        body = self._post(payload)
        
        response_text = str(body["response"])
        if not response_text.strip():
            raise AIEngineError(
                f"Ollama returned an empty response for model {self.model!r}. "
                f"{self._diagnose(prompt, system, body)}"
            )
            
        return response_text


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Parse the JSON in an LLM answer, tolerating code fences or surrounding prose."""
    candidates = [text.strip(), *(block.strip() for block in _FENCE.findall(text))]
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    starts = [index for index in (text.find("{"), text.find("[")) if index != -1]
    if starts:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[min(starts):])
            return value
        except json.JSONDecodeError:
            pass
    raise ValueError("no valid JSON found in the AI answer")
