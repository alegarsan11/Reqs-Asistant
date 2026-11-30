"""Gherkin Generator: turns a requirement into Given/When/Then acceptance scenarios."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reqs_asistant.ai import prompts
from reqs_asistant.ai.engine import AIEngine, extract_json
from reqs_asistant.errors import GherkinGenerationError
from reqs_asistant.models import ArtifactKind, Feature, LinkType, Requirement, Scenario
from reqs_asistant.persistence.traceability import TraceabilityMatrix

STEP_KEYWORDS = ("Given", "When", "Then", "And", "But")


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

        # A regeneration replaces the previous scenarios of this requirement.
        self._matrix.unlink_all(requirement.id, LinkType.VERIFIED_BY)
        for scenario in feature.scenarios:
            self._matrix.register_artifact(scenario.id, ArtifactKind.SCENARIO, str(path))
            self._matrix.link(requirement.id, scenario.id, LinkType.VERIFIED_BY)
        return feature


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
