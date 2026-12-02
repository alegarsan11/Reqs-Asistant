"""Domain model shared by every layer of the architecture."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RequirementLevel(StrEnum):
    HLR = "HLR"  # High-Level Requirement
    LLR = "LLR"  # Low-Level Requirement


class ArtifactKind(StrEnum):
    SCENARIO = "SCENARIO"
    ROBOT_TEST = "ROBOT_TEST"


class LinkType(StrEnum):
    REFINES = "REFINES"  # HLR -> LLR
    VERIFIED_BY = "VERIFIED_BY"  # requirement -> Gherkin scenario
    IMPLEMENTED_BY = "IMPLEMENTED_BY"  # Gherkin scenario -> Robot Framework test case


class TraceStatus(StrEnum):
    NOT_COVERED = "NOT_COVERED"  # no test traced to the requirement
    PENDING = "PENDING"  # tests exist but some were not run or were skipped
    PASS = "PASS"  # every traced test passed in its latest run
    FAIL = "FAIL"  # at least one traced test failed in its latest run


@dataclass(frozen=True)
class Requirement:
    id: str
    level: RequirementLevel
    title: str
    text: str
    rationale: str = ""
    parent_id: str | None = None
    source: str = ""
    created_at: str = field(default_factory=utc_now)
    preconditions: tuple[str, ...] = ()
    trigger: str = ""
    postconditions: tuple[str, ...] = ()
    acceptance_criteria: tuple[str, ...] = ()
    priority: str = ""
    verification_method: str = ""


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    steps: tuple[str, ...]


@dataclass(frozen=True)
class Feature:
    requirement_id: str
    title: str
    description: str
    scenarios: tuple[Scenario, ...]
    libraries: tuple[tuple[str, str], ...] = ()  # proposed (name, reason)

    def to_gherkin(self) -> str:
        lines = [f"# Library: {name} - {reason}" for name, reason in self.libraries]
        lines += [f"@{self.requirement_id}", f"Feature: {self.requirement_id} {self.title}"]
        if self.description:
            lines.append(f"  {self.description}")
        for scenario in self.scenarios:
            lines += ["", f"  @{scenario.id}", f"  Scenario: {scenario.name}"]
            lines += [f"    {step}" for step in scenario.steps]
        return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class ExecutionRecord:
    test_id: str
    status: str  # PASS / FAIL / SKIP, as reported by Robot Framework
    message: str = ""


@dataclass(frozen=True)
class TraceRow:
    requirement_id: str
    level: RequirementLevel
    title: str
    parent_id: str | None
    scenarios: tuple[str, ...]
    tests: tuple[str, ...]
    status: TraceStatus
