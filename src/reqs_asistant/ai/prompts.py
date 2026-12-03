"""Prompts sent to the AI engine. Structured answers are requested as JSON to validate them."""

from __future__ import annotations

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
    '{"scenarios": [{"name": "<scenario name>", "steps": ["Given ...", "When ...", "Then ..."]}], '
    '"libraries": [{"name": "<Robot Framework library>", "reason": "<why it is needed>"}]}'
)


SYSTEM_INTENT_CLASSIFIER = (
    "You classify messages sent to a requirements engineering assistant. Messages may be in "
    "Spanish, English or a mix of both. Understand what the user means, not only the words "
    "used. Answer only with JSON."
)

_INTENT_SHAPE = '{"wants_tests": true|false, "need_text": "<text copied from the message>"}'

SYSTEM_REQUIREMENTS_REVIEWER = (
    "You are an independent reviewer of airborne software requirements under DO-178C. "
    "Judge only the text you are given against the checklist you are given. Never invent "
    "values, features, parent requirements or clauses of the standard. Base every judgement on "
    "the excerpts of the standard you are given and cite only sections that appear in them. "
    "Answer only with JSON."
)

_VALIDATION_SHAPE = (
    '{"findings": [{"criterion": "<criterion id>", '
    '"status": "CUMPLE|MEJORABLE|FALTA|NO_APLICA|NO_EVALUABLE", '
    '"why": "<reason, in Spanish>", "suggestion": "<how to fix it, in Spanish>", '
    '"evidence": "<section of the excerpts that supports the status and what it asks>"}], '
    '"proposed_text": "<improved requirement>"}'
)


def validation_prompt(
    text: str, level: str, checklist: str, excerpts: str = "", context: str = ""
) -> str:
    return (
        f"Review the {level} requirement below against every criterion of the checklist.\n"
        "Status: CUMPLE if it is satisfied, MEJORABLE if it is partly satisfied, FALTA if "
        "required information is missing or the criterion is violated, NO_APLICA if it does "
        "not concern this requirement, NO_EVALUABLE if judging it needs information that is "
        "not in the text (such as parent requirements).\n"
        "In why, quote the words of the requirement that justify the status. Leave suggestion "
        "empty for CUMPLE and NO_APLICA. In evidence, name the section of the excerpts that "
        "the criterion traces to and say briefly what it asks; leave it empty if no excerpt "
        "covers it. Write why, suggestion and evidence in Spanish.\n"
        "proposed_text rewrites the requirement in its original language, writing "
        "<TBD: what is missing> instead of any value that is not in the text.\n\n"
        f"Checklist (each criterion with the clause it traces to):\n{checklist}\n\n"
        + (f'Excerpts of DO-178C:\n"""\n{excerpts}\n"""\n\n' if excerpts else "")
        + (f"{context}\n\n" if context else "")
        + f"Return JSON with exactly this shape: {_VALIDATION_SHAPE}\n\n"
        f'Requirement:\n"""\n{text.strip()}\n"""'
    )


def intent_prompt(message: str) -> str:
    return (
        "Decide whether the user is asking you to produce tests now (test cases, test "
        "procedures, Gherkin or Robot Framework).\n"
        "wants_tests is false if the message only states a need or asks for requirements, "
        "if it describes a system that must test or generate tests, or if the user says they "
        "do not want tests yet.\n"
        "need_text is the part of the message that states a new need to turn into "
        "requirements, copied word for word without the request for tests. It is empty if the "
        "message only asks for tests. A description of an existing requirement referred to by "
        "its ID (such as HLR-010) is not a new need.\n"
        f"Return JSON with exactly this shape: {_INTENT_SHAPE}\n\n"
        f'Message:\n"""\n{message.strip()}\n"""'
    )


SYSTEM_STANDARD_EXPERT = (
    "You answer questions about DO-178C using the excerpts you are given. Some are a summary "
    "and others come from the user's local copy of the standard; prefer the local copy if they "
    "differ. Cite the section of what you state. If the excerpts do not contain the answer, say "
    "so. Never invent clauses, objectives or figures. Answer in the language of the question, "
    "in plain text."
)


def standard_prompt(question: str, excerpts: str) -> str:
    return f'Excerpts:\n"""\n{excerpts}\n"""\n\nQuestion:\n"""\n{question.strip()}\n"""'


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


def _context(requirement: Requirement) -> str:
    details = [
        ("Parent requirement", requirement.parent_id or ""),
        ("Rationale", requirement.rationale),
        ("Preconditions", "; ".join(requirement.preconditions)),
        ("Trigger", requirement.trigger),
        ("Postconditions", "; ".join(requirement.postconditions)),
        ("Acceptance criteria", "; ".join(requirement.acceptance_criteria)),
    ]
    return "".join(f"{label}: {value}\n" for label, value in details if value)


def gherkin_prompt(requirement: Requirement) -> str:
    return (
        f"Write Gherkin scenarios that verify requirement {requirement.id}.\n"
        f"{requirement.id}: {requirement.text}\n"
        f"{_context(requirement)}\n"
        "Also propose the Robot Framework libraries useful to implement the steps, only if "
        "the context justifies them (for example RequestsLibrary, Browser, SeleniumLibrary, "
        "DatabaseLibrary, SSHLibrary, SerialLibrary, Process, OperatingSystem, Collections).\n"
        "Rules: every step starts with Given, When, Then, And or But; each scenario starts "
        "with Given or When and has at least one Then; include at least one normal-range and "
        "one robustness scenario when applicable. Ensure the steps clearly describe the "
        "flow: Given (preconditions), When (action), Then (expected result).\n"
        "Keep scenarios short: prefer exactly one Given, one When and one Then, and use at "
        "most one And per scenario; describe related preconditions as one meaningful state. "
        "Reuse exactly the same wording for repeated steps and write repeated values "
        "identically; put literal text values between double quotes.\n"
        "Keywords recommendation: Use concrete actions like 'Verify', 'Check', 'Login', 'Submit', "
        "'Navigate' for When steps, and 'Is equal', 'Contains', 'Visible' for Then steps.\n"
        f"Return JSON with exactly this shape: {_SCENARIOS_SHAPE}"
     )
