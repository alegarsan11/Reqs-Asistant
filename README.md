# Reqs-Asistant
This is a repository to create a local Environment of AI to support the elicitation of Requirements.

It uses a local **Gemma 4** model (served by [Ollama](https://ollama.com)) to elicit High-Level and
Low-Level Requirements (HLR/LLR), derive Gherkin acceptance scenarios and Robot Framework test
suites from them, run those suites and keep a **traceability matrix** as DO-178C (DAL-D) evidence.

## Architecture

```mermaid
flowchart TD
    AIEngine["AI Engine (Gemma 4)"] -->|Prompts| REM["Requirement Elicitation Module"]
    AIEngine -->|Text generation| GG["Gherkin Generator"]
    REM -->|HLR/LLR| RR[(Requirement Repository)]
    REM --> GG
    GG -->|Given/When/Then| RG["RobotFramework Generator"]
    RG -->|Robot suites| TEE["Test Execution Engine"]
    REM -.-> TM["Traceability Matrix (DO-178C DAL-D)"]
    GG -.-> TM
    RG -.-> TM
    TEE -.->|Results| TM
    RR -.->|Queries| TM
```

| Component | Module |
|---|---|
| AI Engine | `reqs_asistant.ai.engine` (`OllamaEngine`), prompts in `reqs_asistant.ai.prompts` |
| Requirement Elicitation Module | `reqs_asistant.core.elicitation` |
| Gherkin Generator | `reqs_asistant.core.gherkin_generator` |
| RobotFramework Generator | `reqs_asistant.core.robot_generator` |
| Test Execution Engine | `reqs_asistant.execution.runner` |
| Requirement Repository | `reqs_asistant.persistence.repository` (SQLite) |
| Traceability Matrix | `reqs_asistant.persistence.traceability` |

## Requirements

- Python 3.11 or newer.
- [Ollama](https://ollama.com) running locally with a Gemma 4 model, e.g.:

  ```bash
  ollama pull gemma4:12b   # check the exact tag with `ollama list` and set REQS_AI_MODEL if it differs
  ollama serve
  ```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

This installs Robot Framework and the `reqs-asistant` command (also available as
`python -m reqs_asistant`).

## Quick Start
To run the project quickly, use the included launch script (it will start the web interface automatically):

```bash
chmod +x run.sh
./run.sh
```

To run the unit tests:
```bash
./run.sh test
```

## Configuration
 
All settings are environment variables. You can provide them via the `.env` file or directly in your shell.
 
| Variable | Default | Description |
|---|---|---|
| `REQS_AI_MODEL` | `gemma4:12b` | Ollama model used by the AI engine |
| `REQS_AI_URL` | `http://localhost:11434` | Ollama base URL |
| `REQS_AI_TIMEOUT` | `300` | Seconds to wait for each AI answer |
| `REQS_DB_PATH` | `reqs.db` | SQLite database with requirements and traceability data |
| `REQS_OUTPUT_DIR` | `output` | Folder for features, Robot suites and execution results |
 
To customize settings, create a `.env` file in the project root.


## Usage

```bash
# 1. Elicit HLRs from stakeholder needs (a text file, or '-' to read stdin)
reqs-asistant elicit needs.txt

# 2. Refine an HLR into LLRs using design information
reqs-asistant elicit design.txt --level LLR --parent HLR-001
reqs-asistant list

# 3. Generate the Gherkin feature and the Robot Framework suite of a requirement
reqs-asistant generate HLR-001

# 4. Implement the step keywords, then run the suites
reqs-asistant run              # or: reqs-asistant run HLR-001

# 6. Launch the web-based chatbot interface (Flask)
python -m reqs_asistant.web
```

The web interface (http://127.0.0.1:8000) shows each elicited HLR as a card and includes a read-only
viewer for the files in `sandbox/`.

Each requirement has a statement and rationale plus, when the input supports them, preconditions,
trigger, postconditions, acceptance criteria, priority and verification method. Existing databases
are upgraded automatically.

Generated files in `sandbox/`:
- `requirements.md`: A markdown file containing all elicited requirements with every formatted field.
- `requirements.robot`: A Robot Framework suite with one documented test case per requirement, marked
  as skipped until implemented.

- `features/HLR-001.feature`: Gherkin scenarios tagged `@HLR-001` and `@HLR-001-SC01`, ...
- `robot/HLR-001.robot`: one test case per scenario, tagged with the requirement, scenario and test
  id (`TC-HLR-001-SC01`). **It is rewritten on every `generate`; do not edit it.**
- `robot/HLR-001.resource`: one keyword per step. Implement the real test steps here. It is never
  overwritten: later generations only append stubs for new steps. Stubs call `Skip`, so an
  unimplemented test is reported as pending and never as passed. If you implement a step with
  embedded arguments, delete the generated stub with the literal name.
- `results/`: Robot Framework `output.xml`, `log.html` and `report.html` of the last run.

## DO-178C traceability

The matrix links every requirement to its scenarios, Robot test cases and the latest execution
result (HLR → LLR links are recorded too). Each requirement gets a status:

| Status | Meaning |
|---|---|
| `NOT_COVERED` | No test is traced to the requirement |
| `PENDING` | Tests exist but some were not run or were skipped |
| `PASS` | Every traced test passed in its latest run |
| `FAIL` | At least one traced test failed in its latest run |

DAL-D requires requirements-based verification of the HLRs; `trace` lists the HLRs that are not
`PASS`, and `trace --strict` exits with code 1 while any remain, so it can be used as a CI gate.

This tool helps produce traceability evidence, but it is not a qualified tool (DO-330). Every
requirement, scenario and test generated by the AI must be reviewed by an engineer.

## Development

```bash
ruff check .
pytest
```

The tests replace Gemma with a fake engine, so they do not need Ollama.
