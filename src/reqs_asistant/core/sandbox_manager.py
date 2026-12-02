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


class SandboxManager:
    def __init__(self, base_dir: Path = Path("sandbox")):
        self.base_dir = base_dir

    def setup(self) -> None:
        """Create the sandbox directory if it doesn't exist."""
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def generate_files(self, requirements: list[Requirement]) -> None:
        """Generate the requirements .md file in the sandbox folder."""
        self.setup()
        
        # Generate .md file
        md_path = self.base_dir / "requirements.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("# Requirements\n\n")
            for req in requirements:
                f.write(_markdown(req))
