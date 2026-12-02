"""Project Scaffolder: turns Gherkin features into a small modular Python project.

The project has one step library per requirement, a ``config.py`` with the variables, an
optional HTTP server and one Robot Framework suite per requirement. The suites are rewritten on
every run; the Python files belong to the engineer and are never overwritten (step modules only
get stubs appended for new steps). The code comes from fixed templates, not from the AI.
"""

from __future__ import annotations

import ast
import itertools
import keyword
import re
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path

from reqs_asistant.core.robot_generator import keyword_name, render_suite
from reqs_asistant.core.test_case_base import TestCaseGenerator
from reqs_asistant.errors import ScaffoldError
from reqs_asistant.models import Feature
from reqs_asistant.persistence.traceability import TraceabilityMatrix

_PROJECT_NAME = re.compile(r"[a-z][a-z0-9_]*")
_VARIABLE_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
_RESERVED_NAMES = {"flask", "pytest", "reqs_asistant", "robot", "tests"}
_LITERAL = re.compile(r'"[^"]*"|(?<![\w.-])-?\d+(?:\.\d+)?(?!\w|\.\d)')
_PLACEHOLDER = re.compile(r"\$\{[^}]*\}")
_SERVER_VARIABLES = {"HOST": "127.0.0.1", "PORT": "8080"}
_IMPORTS = {
    "SkipExecution": "from robot.api import SkipExecution",
    "keyword": "from robot.api.deco import keyword",
}

_CONFIG = '''"""Variables of __PKG__. Override any of them with the __PREFIX___<NAME> environment variable."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Config:
__FIELDS__


def load_config(env: Mapping[str, str] | None = None) -> Config:
    env = os.environ if env is None else env
    return Config(**{f.name: env.get(f"__PREFIX___{f.name}", f.default) for f in fields(Config)})
'''

_SERVER = '''"""HTTP server of __PKG__. Add your endpoints to ROUTES."""

from __future__ import annotations

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from __PKG__.config import Config, load_config

ROUTES: dict[str, Callable[[Config], dict]] = {
    "/health": lambda config: {"status": "ok"},
}


def make_server(config: Config) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            route = ROUTES.get(self.path.partition("?")[0])
            if route is None:
                self.send_error(404)
                return
            body = json.dumps(route(config)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return ThreadingHTTPServer((config.HOST, int(config.PORT)), Handler)


def main() -> None:
    config = load_config()
    with make_server(config) as server:
        print(f"Serving on http://{config.HOST}:{server.server_port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
'''

_PYPROJECT = """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "__PKG__"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["robotframework>=7.0"]

[tool.setuptools.packages.find]
include = ["__PKG__*"]
"""


def parse_variables(assignments: Sequence[str]) -> dict[str, str]:
    """Turn ``NAME=VALUE`` strings into a dictionary."""
    variables: dict[str, str] = {}
    for assignment in assignments:
        name, separator, value = assignment.partition("=")
        if not separator or not _VARIABLE_NAME.fullmatch(name):
            raise ScaffoldError(f"Invalid variable {assignment!r}: use UPPER_CASE_NAME=value")
        variables[name] = value
    return variables


def check_project_name(name: str) -> None:
    if (
        not _PROJECT_NAME.fullmatch(name)
        or keyword.iskeyword(name)
        or name in sys.stdlib_module_names
        or name in _RESERVED_NAMES
    ):
        raise ScaffoldError(
            f"Invalid project name {name!r}: use a lower_case Python package name "
            "that does not clash with an existing module"
        )


def step_template(step: str) -> tuple[str, int]:
    """Keyword name of a step with its numbers and quoted texts turned into arguments."""
    counter = itertools.count(1)

    def argument(match: re.Match[str]) -> str:
        number = next(counter)
        if match.group().startswith('"'):
            return f'"${{value{number}}}"'
        return f"${{value{number}:[-0-9.]+}}"

    name = _LITERAL.sub(argument, keyword_name(step))
    return name, next(counter) - 1


def _template_key(name: str) -> str:
    return re.sub(r"[\s_]", "", _PLACEHOLDER.sub("${}", name)).lower()


def _function_name(template: str, taken: set[str]) -> str:
    text = unicodedata.normalize("NFKD", _PLACEHOLDER.sub(" ", template))
    slug = re.sub(r"[^a-z0-9]+", "_", text.encode("ascii", "ignore").decode().lower())
    base = f"step_{slug.strip('_')[:60]}".rstrip("_")
    name, number = base, 1
    while name in taken:
        number += 1
        name = f"{base}_{number}"
    taken.add(name)
    return name


def _parse_python(path: Path) -> ast.Module:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        raise ScaffoldError(f"{path} has a syntax error, fix it first: {exc}") from exc


def _render_steps(feature: Feature, path: Path) -> str | None:
    """New content of the step module, or None if no step is missing."""
    known: set[str] = set()
    functions: set[str] = set()
    imported: set[str] = set()
    exists = path.exists()
    if exists:
        for node in _parse_python(path).body:
            if isinstance(node, ast.ImportFrom):
                imported.update(alias.asname or alias.name for alias in node.names)
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            functions.add(node.name)
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and decorator.args:
                    first = decorator.args[0]
                    if isinstance(first, ast.Constant) and isinstance(first.value, str):
                        known.add(_template_key(first.value))

    stubs = []
    for scenario in feature.scenarios:
        for step in scenario.steps:
            template, arguments = step_template(step)
            if _template_key(template) in known:
                continue
            known.add(_template_key(template))
            parameters = ", ".join(f"value{n}: str" for n in range(1, arguments + 1))
            message = f"Pending implementation: {keyword_name(step)}"
            stubs.append(
                f"@keyword({template!r})\n"
                f"def {_function_name(template, functions)}({parameters}) -> None:\n"
                f"    raise SkipExecution({message!r})\n"
            )
    if not stubs:
        return None

    body = "\n\n".join(stubs)
    if not exists:
        header = (
            f'"""Steps of {feature.requirement_id}. '
            'Replace each SkipExecution with the real implementation."""\n\n'
            + "\n".join(_IMPORTS.values())
            + "\n\nROBOT_AUTO_KEYWORDS = False\n"
        )
        return f"{header}\n\n{body}"
    missing = [f"{line}  # noqa: E402" for name, line in _IMPORTS.items() if name not in imported]
    if missing:
        body = "\n".join(missing) + "\n\n\n" + body
    return path.read_text(encoding="utf-8").rstrip("\n") + "\n\n\n" + body


def _check_config(path: Path, required: Mapping[str, str]) -> None:
    declared = {
        item.target.id
        for node in _parse_python(path).body
        if isinstance(node, ast.ClassDef) and node.name == "Config"
        for item in node.body
        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
    }
    missing = sorted(set(required) - declared)
    if missing:
        raise ScaffoldError(
            f"{path} is never overwritten; add these variables to Config by hand: "
            f"{', '.join(missing)}"
        )


def _render_readme(name: str, server: bool) -> str:
    lines = [
        f"# {name}",
        "",
        "Implement the steps in the `steps/` package, then run:",
        "",
        "```bash",
        "robot --pythonpath . tests",
    ]
    if server:
        lines.append(f"python -m {name}.server")
    lines += [
        "```",
        "",
        (
            f"Variables are declared in `{name}/config.py` and overridden with "
            f"`{name.upper()}_<NAME>` environment variables."
        ),
    ]
    return "\n".join(lines) + "\n"


class ProjectScaffolder(TestCaseGenerator):
    """``output_dir`` is the root folder of the project, named like its Python package."""

    def __init__(self, matrix: TraceabilityMatrix, output_dir: Path) -> None:
        super().__init__(matrix, output_dir)
        self.name = self._output_dir.name
        check_project_name(self.name)

    def suite_path(self, requirement_id: str) -> Path:
        return self._output_dir / "tests" / f"{requirement_id}.robot"

    def resource_path(self, requirement_id: str) -> Path:
        return self._output_dir / self.name / "steps" / f"{self._module(requirement_id)}.py"

    @staticmethod
    def _module(requirement_id: str) -> str:
        return re.sub(r"\W", "_", requirement_id).lower()

    def generate(
        self, feature: Feature, variables: Mapping[str, str] | None = None, server: bool = False
    ) -> Path:
        """Create or update the project with ``feature`` and trace its test cases."""
        variables = dict(variables or {})
        required = {**_SERVER_VARIABLES, **variables} if server else variables
        package = self._output_dir / self.name
        config = package / "config.py"
        if config.exists():
            _check_config(config, required)

        # Rendered before writing anything, so a broken step module leaves the project untouched.
        steps_path = self.resource_path(feature.requirement_id)
        steps = _render_steps(feature, steps_path)

        fields = "\n".join(f"    {key}: str = {value!r}" for key, value in required.items())
        # The variable values are inserted last so they are never treated as placeholders.
        config_text = (
            _CONFIG.replace("__PKG__", self.name)
            .replace("__PREFIX__", self.name.upper())
            .replace("__FIELDS__", fields or "    pass")
        )
        once = {
            package / "__init__.py": f'"""{self.name} package."""\n',
            package / "steps" / "__init__.py": '"""Step libraries, one per requirement."""\n',
            config: config_text,
            self._output_dir / "pyproject.toml": _PYPROJECT.replace("__PKG__", self.name),
            self._output_dir / "README.md": _render_readme(self.name, server),
        }
        if server:
            once[package / "server.py"] = _SERVER.replace("__PKG__", self.name)
        for path, content in once.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
        if steps is not None:
            steps_path.write_text(steps, encoding="utf-8")

        suite_path = self.suite_path(feature.requirement_id)
        suite_path.parent.mkdir(parents=True, exist_ok=True)
        library = f"{self.name}.steps.{self._module(feature.requirement_id)}"
        suite_path.write_text(render_suite(feature, library, "Library"), encoding="utf-8")
        self._trace_tests(feature, suite_path)
        return suite_path
