"""RobotFramework Generator: turns Gherkin features into executable Robot Framework suites.

For each requirement it writes two files:

* ``<REQ>.robot``: one test case per scenario, tagged with the requirement, scenario and test
  ids. It is rewritten on every generation, so it must not be edited by hand.
* ``<REQ>.resource``: one keyword per step. It is created with stubs that ``Skip`` (pending)
  and is never overwritten: later generations only append stubs for new steps, so the
  keywords implemented by the engineer are kept.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from pathlib import Path

from reqs_asistant.core.libraries import render_proposal
from reqs_asistant.core.test_case_base import TestCaseGenerator, robot_test_id
from reqs_asistant.models import Feature

SEP = "    "
_STEP_PREFIX = re.compile(r"^(Given|When|Then|And|But)\s+")
_CELL_SPLIT = re.compile(r"\s{2,}|\t")
# Quoted texts and numbers (also with thousands separators, like 30,000).
_LITERAL = re.compile(r'"[^"]+"|(?<![\w.,-])-?\d+(?:,\d{3})*(?:\.\d+)?(?!\w|[.,]\d)')
_PLACEHOLDER = re.compile(r"\$\{[^}]*\}")
_CUSTOM_PATTERN = re.compile(r"(\$\{value\d+):[^}]*\}")
_NOT_A_UNIT = frozenset(
    [
        "a", "an", "and", "are", "at", "by", "for", "in", "is",
        "of", "on", "or", "the", "then", "to", "when", "with", "within",
    ]
)


def sanitize(text: str) -> str:
    """Neutralise Robot Framework syntax in free text coming from the AI.

    Braces become parentheses (no ${variables}), backslashes become slashes (no escapes),
    whitespace collapses to single spaces (no cell separators) and leading '#'/'.' are
    removed (no comments or '...' continuation lines).
    """
    text = text.replace("\\", "/").replace("{", "(").replace("}", ")")
    return " ".join(text.split()).lstrip("#. ")


def keyword_name(step: str) -> str:
    """Keyword implementing a Gherkin step: the step text without its Given/When/... prefix."""
    return sanitize(_STEP_PREFIX.sub("", step, count=1)) or "unnamed step"


def _normalize(name: str) -> str:
    # Robot Framework matches keyword names ignoring case, spaces and underscores.
    return re.sub(r"[\s_]", "", name).lower()


def step_keywords(feature: Feature) -> list[str]:
    unique: dict[str, str] = {}
    for scenario in feature.scenarios:
        for step in scenario.steps:
            name = keyword_name(step)
            unique.setdefault(_normalize(name), name)
    return list(unique.values())


def keyword_template(name: str) -> str:
    """Keyword name with its numbers and quoted texts turned into embedded arguments."""
    number = 0

    def argument(match: re.Match[str]) -> str:
        nonlocal number
        number += 1
        if match[0].startswith('"'):
            return f'"${{value{number}}}"'
        return f"${{value{number}:[-0-9.,]+}}"

    return _LITERAL.sub(argument, name)


def _template_key(name: str) -> str:
    return _PLACEHOLDER.sub("${}", _normalize(name))


def new_keywords(feature: Feature, resource_text: str) -> list[str]:
    """Keyword templates needed by the steps of ``feature`` and missing in ``resource_text``."""
    defined = defined_keywords(resource_text)
    known = {_template_key(name) for name in defined}
    missing: list[str] = []
    for name in step_keywords(feature):
        template = keyword_template(name)
        key = _template_key(template)
        if _normalize(name) not in defined and key not in known:
            known.add(key)
            missing.append(template)
    return missing


def suite_variables(feature: Feature, keep_literal: Collection[str]) -> dict[str, str]:
    """Variable name of every literal used at least twice in the steps of ``feature``.

    Steps whose normalised keyword name is in ``keep_literal`` are left untouched.
    """
    counts: dict[str, int] = {}
    bases: dict[str, str] = {}
    for scenario in feature.scenarios:
        for step in scenario.steps:
            name = keyword_name(step)
            if _normalize(name) in keep_literal:
                continue
            for match in _LITERAL.finditer(name):
                literal = match[0]
                counts[literal] = counts.get(literal, 0) + 1
                if literal.startswith('"'):
                    bases.setdefault(literal, "TEXT_VALUE")
                    continue
                word = re.match(r"\s*([A-Za-z]+)", name[match.end() :])
                unit = word[1] if word and word[1].lower() not in _NOT_A_UNIT else ""
                bases.setdefault(literal, f"{unit.upper()}_VALUE" if unit else "VALUE")

    variables: dict[str, str] = {}
    for literal, count in counts.items():
        value = literal.strip('"')
        if count < 2 or value != value.strip():
            continue
        candidate, number = bases[literal], 1
        while candidate in variables.values():
            number += 1
            candidate = f"{bases[literal]}_{number}"
        variables[literal] = candidate
    return variables


def _use_variables(name: str, variables: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        literal = match[0]
        if literal not in variables:
            return literal
        reference = f"${{{variables[literal]}}}"
        return f'"{reference}"' if literal.startswith('"') else reference

    return _LITERAL.sub(replace, name)


def render_suite(
    feature: Feature,
    resource_name: str,
    setting: str = "Resource",
    keep_literal: Collection[str] | None = None,
) -> str:
    """Suite of ``feature``; ``setting`` is ``Resource`` or ``Library`` (Python steps).

    Repeated values become suite variables if ``keep_literal`` is given (it may be empty).
    """
    variables = {} if keep_literal is None else suite_variables(feature, keep_literal)
    documentation = sanitize(f"Generated from {feature.requirement_id}: {feature.description}")
    lines = [
        "*** Settings ***",
        f"Documentation{SEP}{documentation}",
        f"...{SEP}Regenerated by reqs-asistant: implement the steps in {resource_name}, not here.",
        f"{setting}{SEP}{resource_name}",
        "",
    ]
    if variables:
        lines.append("*** Variables ***")
        for literal, variable in variables.items():
            value = literal.strip('"')
            if value.startswith("#"):
                value = f"\\{value}"
            lines.append(f"${{{variable}}}{SEP}{value}")
        lines.append("")
    lines.append("*** Test Cases ***")
    for scenario in feature.scenarios:
        test_id = robot_test_id(scenario.id)
        lines.append(sanitize(f"{test_id} {scenario.name}"))
        lines.append(f"{SEP}[Tags]{SEP}{feature.requirement_id}{SEP}{scenario.id}{SEP}{test_id}")
        for step in scenario.steps:
            name = keyword_name(step)
            if variables and _normalize(name) not in keep_literal:
                name = _use_variables(name, variables)
            lines.append(f"{SEP}{step.split(' ', 1)[0]} {name}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def render_stubs(names: list[str]) -> str:
    lines = ["*** Keywords ***"]
    for name in names:
        message = _CUSTOM_PATTERN.sub(r"\1}", name)
        lines += [
            name,
            f"{SEP}[Documentation]{SEP}Generated stub: replace Skip with the real implementation.",
            f"{SEP}Skip{SEP}Pending implementation: {message}",
            "",
        ]
    return "\n".join(lines).rstrip("\n") + "\n"


def render_resource(feature: Feature) -> str:
    """New keyword resource of ``feature``: one Skip stub per step."""
    header = (
        "*** Settings ***\n"
        f"Documentation{SEP}Step keywords for {feature.requirement_id}. "
        "Replace each Skip with the real implementation.\n\n"
    )
    return header + render_stubs(new_keywords(feature, ""))


def defined_keywords(resource_text: str) -> set[str]:
    """Normalised names of the keywords defined in a Robot Framework resource file."""
    names: set[str] = set()
    in_keywords = False
    for line in resource_text.splitlines():
        if line.startswith("*"):
            in_keywords = "keyword" in line.lower()
        elif in_keywords and line.strip() and not line[0].isspace() and not line.startswith("#"):
            names.add(_normalize(_CELL_SPLIT.split(line, maxsplit=1)[0]))
    return names


class RobotFrameworkGenerator(TestCaseGenerator):
    def suite_path(self, requirement_id: str) -> Path:
        return self._output_dir / f"{requirement_id}.robot"

    def resource_path(self, requirement_id: str) -> Path:
        return self._output_dir / f"{requirement_id}.resource"

    def generate(self, feature: Feature) -> Path:
        """Write the suite (and keyword resource) for ``feature`` and trace its test cases."""
        suite_path = self.suite_path(feature.requirement_id)
        resource_path = self.resource_path(feature.requirement_id)
        suite_path.parent.mkdir(parents=True, exist_ok=True)
        self._update_resource(feature, resource_path)
        keywords = defined_keywords(resource_path.read_text(encoding="utf-8"))
        suite = render_suite(feature, resource_path.name, keep_literal=keywords)
        suite_path.write_text(suite, encoding="utf-8")
        proposal = suite_path.with_suffix(".libs.md")
        if feature.libraries:
            text = render_proposal(feature.requirement_id, feature.libraries)
            proposal.write_text(text, encoding="utf-8")
        else:
            proposal.unlink(missing_ok=True)
        self._trace_tests(feature, suite_path)
        return suite_path

    @staticmethod
    def _update_resource(feature: Feature, resource: Path) -> None:
        if not resource.exists():
            resource.write_text(render_resource(feature), encoding="utf-8")
            return
        current = resource.read_text(encoding="utf-8")
        missing = new_keywords(feature, current)
        if missing:
            resource.write_text(
                current.rstrip("\n") + "\n\n" + render_stubs(missing), encoding="utf-8"
            )

