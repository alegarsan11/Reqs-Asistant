import re
from pathlib import Path

from reqs_asistant.models import Requirement


def _markdown(req: Requirement) -> str:
    lines = [f"## {req.id}: {req.title}", "", req.text, ""]
    details = [
        ("Level", str(req.level)),
        ("Parent", req.parent_id),
        ("Priority", req.priority),
        ("Verification method", req.verification_method),
        ("Trigger", req.trigger),
        ("Rationale", req.rationale),
    ]
    lines += [f"- **{label}**: {value}" for label, value in details if value]
    sections = [
        ("Preconditions", req.preconditions),
        ("Postconditions", req.postconditions),
        ("Acceptance criteria", req.acceptance_criteria),
    ]
    for label, items in sections:
        if items:
            lines += ["", f"### {label}", ""]
            lines += [f"- {item}" for item in items]
    lines += ["", "---", "", ""]
    return "\n".join(lines)


def _robot_escape(value: str) -> str:
    """Keep Robot Framework from reading AI text as variables or escapes."""
    return re.sub(r"([$@&%])\{", r"\\\1{", value.replace("\\", "\\\\"))


def _robot_case(req: Requirement) -> str:
    documentation = [req.text]
    documentation += [f"Precondition: {item}" for item in req.preconditions]
    if req.trigger:
        documentation.append(f"Trigger: {req.trigger}")
    documentation += [f"Postcondition: {item}" for item in req.postconditions]
    documentation += [f"Acceptance: {item}" for item in req.acceptance_criteria]
    lines = [f"{req.id} {req.title}", f"    [Documentation]    {_robot_escape(documentation[0])}"]
    lines += [f"    ...    {_robot_escape(line)}" for line in documentation[1:]]
    lines += [f"    [Tags]    {req.id}", "    Skip    Not implemented yet", "", ""]
    return "\n".join(lines)


class SandboxManager:
    def __init__(self, base_dir: Path = Path("sandbox")):
        self.base_dir = base_dir

    def setup(self) -> None:
        """Create the sandbox directory if it doesn't exist."""
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def generate_files(self, requirements: list[Requirement]) -> None:
        """Generate .md and .robot files in the sandbox folder."""
        self.setup()
        
        # Generate .md file
        md_path = self.base_dir / "requirements.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("# Requirements\n\n")
            for req in requirements:
                f.write(_markdown(req))

        # Generate .robot file
        robot_path = self.base_dir / "requirements.robot"
        with open(robot_path, "w", encoding="utf-8") as f:
            f.write("*** Settings ***\n")
            f.write("Documentation    Generated requirements suite\n\n")
            f.write("*** Test Cases ***\n")
            for req in requirements:
                f.write(_robot_case(req))
