from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from reqs_asistant.models import ArtifactKind, Feature, LinkType
from reqs_asistant.persistence.traceability import TraceabilityMatrix


def robot_test_id(scenario_id: str) -> str:
    return f"TC-{scenario_id}"


class TestCaseGenerator(ABC):
    """Base class for generating test cases from Gherkin features."""

    __test__ = False  # not a pytest test class

    def __init__(self, matrix: TraceabilityMatrix, output_dir: Path) -> None:
        self._matrix = matrix
        self._output_dir = Path(output_dir)

    @abstractmethod
    def generate(self, feature: Feature) -> Path:
        """Write the test suite and trace its test cases."""

    @abstractmethod
    def suite_path(self, requirement_id: str) -> Path:
        """Return the path to the main test suite file."""

    @abstractmethod
    def resource_path(self, requirement_id: str) -> Path:
        """Return the path to the file where the steps are implemented."""

    def _trace_tests(self, feature: Feature, suite_path: Path) -> None:
        for scenario in feature.scenarios:
            test_id = robot_test_id(scenario.id)
            self._matrix.unlink_all(scenario.id, LinkType.IMPLEMENTED_BY)
            self._matrix.register_artifact(test_id, ArtifactKind.ROBOT_TEST, str(suite_path))
            self._matrix.link(scenario.id, test_id, LinkType.IMPLEMENTED_BY)
