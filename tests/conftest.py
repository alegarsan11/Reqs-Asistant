import json

import pytest

from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix


class FakeEngine:
    """Deterministic stand-in for Gemma: returns the canned responses in order."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, *, system=None, json_mode=False):
        self.calls.append({"prompt": prompt, "system": system, "json_mode": json_mode})
        if not self.responses:
            raise AssertionError("FakeEngine received an unexpected call")
        response = self.responses.pop(0)
        return response if isinstance(response, str) else json.dumps(response)


@pytest.fixture(autouse=True)
def _isolated_cwd(monkeypatch, tmp_path):
    """Relative default paths (sandbox/, data/) must never touch the working copy."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def make_engine():
    return FakeEngine


@pytest.fixture
def conn():
    connection = connect(":memory:")
    yield connection
    connection.close()


@pytest.fixture
def repository(conn):
    return RequirementRepository(conn)


@pytest.fixture
def matrix(conn, repository):
    return TraceabilityMatrix(conn, repository)
