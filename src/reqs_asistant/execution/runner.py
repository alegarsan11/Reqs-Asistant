"""Test Execution Engine: runs Robot Framework suites and feeds results to the matrix."""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path

from robot import run as run_robot
from robot.api import ExecutionResult, ResultVisitor

from reqs_asistant.errors import ExecutionError
from reqs_asistant.models import ExecutionRecord
from reqs_asistant.persistence.traceability import TraceabilityMatrix

TEST_TAG_PREFIX = "TC-"
# Robot Framework return codes 0-250 are the number of failed tests; above 250 is an error.
_RC_MAX_FAILURES = 250


class _ResultCollector(ResultVisitor):
    def __init__(self) -> None:
        self.records: list[ExecutionRecord] = []

    def visit_test(self, test) -> None:
        test_id = next(
            (str(tag) for tag in test.tags if str(tag).upper().startswith(TEST_TAG_PREFIX)),
            None,
        )
        if test_id is not None:
            self.records.append(
                ExecutionRecord(test_id=test_id, status=test.status, message=test.message)
            )


class TestExecutionEngine:
    __test__ = False  # not a pytest test class

    def __init__(self, matrix: TraceabilityMatrix, output_dir: Path) -> None:
        self._matrix = matrix
        self._output_dir = Path(output_dir)

    def run(self, robot_files: Sequence[Path]) -> list[ExecutionRecord]:
        """Run the suites, keep output.xml/log.html/report.html as evidence, record results."""
        files = [Path(path) for path in robot_files]
        if not files:
            raise ExecutionError("There are no Robot Framework suites to execute")
        missing = [str(path) for path in files if not path.exists()]
        if missing:
            raise ExecutionError(f"Robot Framework suites not found: {', '.join(missing)}")

        self._output_dir.mkdir(parents=True, exist_ok=True)
        console = io.StringIO()
        rc = run_robot(
            *(str(path) for path in files),
            outputdir=str(self._output_dir),
            output="output.xml",
            stdout=console,
            stderr=console,
        )
        if rc > _RC_MAX_FAILURES:
            raise ExecutionError(
                f"Robot Framework could not run the suites (rc={rc}):\n{console.getvalue()}"
            )

        collector = _ResultCollector()
        ExecutionResult(str(self._output_dir / "output.xml")).visit(collector)
        for record in collector.records:
            self._matrix.record_result(record)
        return collector.records
