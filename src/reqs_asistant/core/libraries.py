"""Robot Framework libraries that can be proposed for a set of test cases."""

from __future__ import annotations

from typing import Any

# Library name -> pip package (empty: shipped with Robot Framework).
CATALOG = {
    "Collections": "",
    "DateTime": "",
    "OperatingSystem": "",
    "Process": "",
    "String": "",
    "XML": "",
    "Browser": "robotframework-browser",
    "DatabaseLibrary": "robotframework-databaselibrary",
    "RequestsLibrary": "robotframework-requests",
    "SeleniumLibrary": "robotframework-seleniumlibrary",
    "SerialLibrary": "robotframework-seriallibrary",
    "SSHLibrary": "robotframework-sshlibrary",
}


def parse_libraries(data: Any) -> tuple[tuple[str, str], ...]:
    """(name, reason) pairs of the AI answer; names outside the catalog are discarded."""
    items = data.get("libraries") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return ()
    names = {name.lower(): name for name in CATALOG}
    found: dict[str, str] = {}
    for item in items:
        entry = item if isinstance(item, dict) else {"name": item}
        name = names.get(str(entry.get("name") or "").strip().lower())
        if name:
            found.setdefault(name, " ".join(str(entry.get("reason") or "").split()))
    return tuple(found.items())


def render_proposal(requirement_id: str, libraries: tuple[tuple[str, str], ...]) -> str:
    lines = [f"# Proposed libraries for {requirement_id}", ""]
    for name, reason in libraries:
        package = CATALOG.get(name, "")
        install = f"`pip install {package}`" if package else "included in Robot Framework"
        detail = f": {reason}" if reason else ""
        lines.append(f"- **{name}** ({install}){detail}")
    return "\n".join(lines) + "\n"
