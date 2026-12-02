import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "run.sh"


def test_shebang_is_the_first_line():
    assert SCRIPT.read_text(encoding="utf-8").startswith("#!/bin/bash\n")


def test_help_lists_the_commands():
    result = subprocess.run(
        ["bash", str(SCRIPT), "help"], check=False, capture_output=True, text=True, timeout=30
    )

    assert result.returncode == 0
    for command in ("web", "setup", "check", "test"):
        assert command in result.stdout
