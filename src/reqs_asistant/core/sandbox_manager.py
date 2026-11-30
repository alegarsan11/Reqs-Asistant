from pathlib import Path
from reqs_asistant.models import Requirement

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
                f.write(f"## {req.title}\n")
                f.write(f"{req.text}\n\n")
                if req.rationale:
                    f.write(f"**Rationale**: {req.rationale}\n\n")
                f.write("---\n\n")

        # Generate .robot file
        robot_path = self.base_dir / "requirements.robot"
        with open(robot_path, "w", encoding="utf-8") as f:
            f.write("*** Settings ***\n")
            f.write("Documentation    Generated requirements suite\n\n")
            f.write("*** Test Cases ***\n")
            for req in requirements:
                f.write(f"{req.id}    {req.title}\n")
                f.write(f"    {req.text}\n\n")
