"""Runtime configuration, read from environment variables (see README)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    ai_model: str = "gemma4:12b"
    ai_base_url: str = "http://localhost:11434"
    ai_timeout: float = 300.0
    ai_num_ctx: int = 16384  # Ollama context window: prompt + answer must fit
    ai_think: bool = False  # reasoning mode of thinking models (gemma4, qwen3...)
    db_path: Path = Path("reqs.db")
    output_dir: Path = Path("output")
    web_host: str = "127.0.0.1"
    web_port: int = 8000
    agent_backend: str = "ollama"
    agent_timeout: float = 600.0
    opencode_command: str = "opencode"
    opencode_model: str = ""
    ea_path: Path | None = None  # Enterprise Architect repository (.qea / .qeax)
    standard_path: Path = Path("standards")  # own documents: a file or a folder, optional

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        defaults = cls()
        return cls(
            ai_model=env.get("REQS_AI_MODEL", defaults.ai_model),
            ai_base_url=env.get("REQS_AI_URL", defaults.ai_base_url),
            ai_timeout=float(env.get("REQS_AI_TIMEOUT", defaults.ai_timeout)),
            ai_num_ctx=int(env.get("REQS_AI_NUM_CTX") or defaults.ai_num_ctx),
            ai_think=env.get("REQS_AI_THINK", "").strip().lower() in ("1", "true", "yes", "si", "sí"),
            db_path=Path(env.get("REQS_DB_PATH", defaults.db_path)),
            output_dir=Path(env.get("REQS_OUTPUT_DIR", defaults.output_dir)),
            ea_path=Path(env["REQS_EA_PATH"]) if env.get("REQS_EA_PATH") else None,
            standard_path=Path(env.get("REQS_STANDARD_PATH") or defaults.standard_path),
        )
