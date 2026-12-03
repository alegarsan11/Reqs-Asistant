"""Gherkin Generator: turns a requirement into Given/When/Then acceptance scenarios."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.core.libraries import parse_libraries
from reqs_asistant.core.robot_generator import RobotFrameworkGenerator
from reqs_asistant.errors import GherkinGenerationError
from reqs_asistant.models import ArtifactKind, Feature, LinkType, Requirement, Scenario
from reqs_asistant.persistence.traceability import TraceabilityMatrix

STEP_KEYWORDS = ("Given", "When", "Then", "And", "But")
_LIBRARY_COMMENT = re.compile(r"#\s*Library:\s*(\S+)(?:\s+-\s*(.*))?")


class GherkinGenerator:
    def __init__(self, engine: AIEngine, matrix: TraceabilityMatrix, output_dir: Path) -> None:
        self._engine = engine
        self._matrix = matrix
        self._output_dir = Path(output_dir)

    def feature_path(self, requirement_id: str) -> Path:
        return self._output_dir / f"{requirement_id}.feature"

    def generate(self, requirement: Requirement) -> Feature:
        """Generate, write and trace the feature file that verifies ``requirement``."""
        feature = generate_feature(self._engine, requirement)
        path = self.feature_path(requirement.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(feature.to_gherkin(), encoding="utf-8")
        self._trace(feature, path)
        return feature

    def load_or_generate(self, requirement: Requirement) -> Feature:
        """Reuse the (possibly hand-reviewed) feature file; generate it only if missing."""
        path = self.feature_path(requirement.id)
        if not path.exists():
            return self.generate(requirement)
        feature = parse_feature(requirement, path.read_text(encoding="utf-8"))
        self._trace(feature, path)
        return feature

    def _trace(self, feature: Feature, path: Path) -> None:
        # The scenarios of the file replace the previous ones of this requirement.
        self._matrix.unlink_all(feature.requirement_id, LinkType.VERIFIED_BY)
        for scenario in feature.scenarios:
            self._matrix.register_artifact(
                scenario.id, ArtifactKind.SCENARIO, str(path), scenario.name
            )
            self._matrix.link(feature.requirement_id, scenario.id, LinkType.VERIFIED_BY)

    def generate_tests(self, requirement: Requirement) -> Path:
        """Generate Robot Framework test files from the Gherkin feature of the requirement."""
        feature = self.load_or_generate(requirement)
        robot = RobotFrameworkGenerator(self._matrix, self._output_dir / "robot")
        path = robot.generate(feature)
        return path


def generate_feature(engine: AIEngine, requirement: Requirement) -> Feature:
    """Ask the AI engine for the scenarios of ``requirement`` and validate them."""
    raw = engine.generate(
        prompts.gherkin_prompt(requirement),
        system=prompts.SYSTEM_TEST_ENGINEER,
        json_mode=True,
    )
    scenarios = tuple(parse_scenarios(requirement.id, raw))
    libraries = parse_libraries(extract_json(raw))
    return Feature(requirement.id, requirement.title, requirement.text, scenarios, libraries)


def parse_feature(requirement: Requirement, text: str) -> Feature:
    """Read back a feature file written by ``Feature.to_gherkin``."""
    found: list[tuple[str, str, list[str]]] = []
    tag = ""
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            tag = line.split()[0][1:]
        elif line.startswith("Scenario:"):
            known = {scenario_id for scenario_id, _, _ in found}
            if not tag.startswith(f"{requirement.id}-SC") or tag in known:
                raise GherkinGenerationError(
                    f"{requirement.id}: every scenario needs a unique @{requirement.id}-SCnn tag"
                )
            found.append((tag, line.removeprefix("Scenario:").strip(), []))
            tag = ""
        elif found:
            found[-1][2].append(" ".join(line.split()))
    if not found:
        raise GherkinGenerationError(f"{requirement.id}: the feature file has no scenarios")
    for _, name, steps in found:
        _validate_steps(requirement.id, name, tuple(steps))
    scenarios = tuple(Scenario(id=i, name=n, steps=tuple(s)) for i, n, s in found)
    comments = (_LIBRARY_COMMENT.fullmatch(line.strip()) for line in text.splitlines())
    libraries = parse_libraries(
        {"libraries": [{"name": m[1], "reason": m[2]} for m in comments if m]}
    )
    return Feature(requirement.id, requirement.title, requirement.text, scenarios, libraries)


def parse_scenarios(requirement_id: str, raw: str) -> list[Scenario]:
    try:
        data: Any = extract_json(raw)
    except ValueError as exc:
        raise GherkinGenerationError(
            f"{requirement_id}: the AI engine returned invalid JSON ({exc})"
        ) from exc
    items = data.get("scenarios") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise GherkinGenerationError(f"{requirement_id}: the AI engine returned no scenarios")

    scenarios: list[Scenario] = []
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict) or not isinstance(item.get("steps"), list):
            raise GherkinGenerationError(
                f"{requirement_id}: scenario #{number} has no list of steps"
            )
        name = " ".join(str(item.get("name") or "").split()) or f"Scenario {number}"
        steps = tuple(" ".join(str(step).split()) for step in item["steps"] if str(step).strip())
        _validate_steps(requirement_id, name, steps)
        scenarios.append(Scenario(id=f"{requirement_id}-SC{number:02d}", name=name, steps=steps))
    return scenarios


def _validate_steps(requirement_id: str, name: str, steps: tuple[str, ...]) -> None:
    where = f"{requirement_id}, scenario '{name}'"
    if not steps:
        raise GherkinGenerationError(f"{where}: no steps")
    keywords = []
    for step in steps:
        keyword, _, text = step.partition(" ")
        if keyword not in STEP_KEYWORDS or not text:
            raise GherkinGenerationError(
                f"{where}: invalid step {step!r} (must start with {', '.join(STEP_KEYWORDS)})"
            )
        keywords.append(keyword)
    if keywords[0] not in ("Given", "When"):
        raise GherkinGenerationError(f"{where}: must start with a Given or When step")
    if "Then" not in keywords:
        raise GherkinGenerationError(f"{where}: needs at least one Then step")
