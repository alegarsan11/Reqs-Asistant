from pathlib import Path

from reqs_asistant.config import Settings


def test_defaults_when_environment_is_empty():
    assert Settings.from_env({}) == Settings()


def test_enterprise_architect_path_is_optional():
    assert Settings.from_env({"REQS_EA_PATH": ""}).ea_path is None
    assert Settings.from_env({"REQS_EA_PATH": "m.qea"}).ea_path == Path("m.qea")


def test_standard_copy_path_can_be_changed():
    assert Settings.from_env({"REQS_STANDARD_PATH": ""}).standard_path == Settings().standard_path
    assert Settings.from_env({"REQS_STANDARD_PATH": "s.txt"}).standard_path == Path("s.txt")


def test_environment_overrides_defaults():
    settings = Settings.from_env(
        {"REQS_AI_MODEL": "gemma4:27b", "REQS_AI_TIMEOUT": "10", "REQS_DB_PATH": "data/r.db"}
    )
    assert settings.ai_model == "gemma4:27b"
    assert settings.ai_timeout == 10.0
    assert settings.db_path == Path("data/r.db")
    assert settings.ai_base_url == "http://localhost:11434"


def test_context_window_and_thinking_mode():
    assert Settings().ai_num_ctx == 16384 and Settings().ai_think is False
    settings = Settings.from_env({"REQS_AI_NUM_CTX": "32768", "REQS_AI_THINK": "1"})
    assert settings.ai_num_ctx == 32768 and settings.ai_think is True
