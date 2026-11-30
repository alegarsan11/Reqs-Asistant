"""Prompts sent to the AI engine. Every answer is requested as JSON so it can be validated."""

from __future__ import annotations

from collections.abc import Sequence

from reqs_asistant.models import Requirement

SYSTEM_REQUIREMENTS_ENGINEER = (
    "You are a senior requirements engineer for airborne software developed under DO-178C. "
    "Write requirements that are atomic, unambiguous, verifiable and free of implementation "
    "details, in the form 'The <system> shall ...'. Never invent features that are not in the "
    "input; if information is missing, state the assumption in the rationale. "
    "For each requirement give its preconditions, trigger, postconditions, measurable "
    "acceptance criteria, priority (High, Medium or Low) and verification method (Test, "
    "Analysis, Inspection or Review). Leave a field empty if the input does not support it. "
    "Answer only with JSON."
)

SYSTEM_TEST_ENGINEER = (
    "You are a verification engineer for DO-178C software. You write requirements-based "
    "acceptance tests in Gherkin covering normal-range and robustness cases. Every scenario "
    "verifies only the given requirement and its steps are concrete and observable. "
    "Answer only with JSON."
)

_REQUIREMENTS_SHAPE = (
    '{"requirements": [{"title": "<short title>", "text": "The system shall ...", '
    '"rationale": "<reason and assumptions>", "preconditions": ["<condition>"], '
    '"trigger": "<event>", "postconditions": ["<resulting state>"], '
    '"acceptance_criteria": ["<measurable criterion>"], "priority": "High|Medium|Low", '
    '"verification_method": "Test|Analysis|Inspection|Review"}]}'
)

_SCENARIOS_SHAPE = (
    '{"scenarios": [{"name": "<scenario name>", "steps": ["Given ...", "When ...", "Then ..."]}]}'
)


def hlr_prompt(source_text: str) -> str:
    return (
        "Extract the high-level requirements (HLR) contained in the stakeholder input below.\n"
        f"Return JSON with exactly this shape: {_REQUIREMENTS_SHAPE}\n\n"
        f'Stakeholder input:\n"""\n{source_text.strip()}\n"""'
    )


def llr_prompt(parent: Requirement, source_text: str) -> str:
    return (
        f"Decompose the high-level requirement {parent.id} into low-level requirements (LLR) "
        "detailed enough to be implemented and tested, using the design information below.\n"
        f"{parent.id}: {parent.text}\n\n"
        f"Return JSON with exactly this shape: {_REQUIREMENTS_SHAPE}\n\n"
        f'Design information:\n"""\n{source_text.strip()}\n"""'
    )


def gherkin_prompt(requirement: Requirement) -> str:
    return (
        f"Write Gherkin scenarios that verify requirement {requirement.id}.\n"
        f"{requirement.id}: {requirement.text}\n\n"
        "Rules: every step starts with Given, When, Then, And or But; each scenario starts "
        "with Given or When and has at least one Then; include at least one normal-range and "
        "one robustness scenario when applicable. Ensure the steps clearly describe the "
        "flow: Given (preconditions), When (action), Then (expected result).\n"
        f"Return JSON with exactly this shape: {_SCENARIOS_SHAPE}"
    )
