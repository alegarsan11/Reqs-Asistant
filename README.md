# Reqs-Asistant

Local AI environment (Gemma 4 served by [Ollama](https://ollama.com)) for DO-178C requirements
elicitation, Gherkin / Robot Framework test generation and traceability.

## Requirements

- Linux (`run.sh` targets Debian and Arch Linux)
- Python 3.11 or newer, with `venv` support
- Ollama, running locally or reachable over the network
- The model, downloaded once: `ollama pull gemma4:12b`

## Quick start

```bash
ollama serve          # in another terminal, if Ollama is not already running
./run.sh setup        # creates venv/, installs the dependencies and checks the system
./run.sh              # starts the web interface at http://127.0.0.1:8000
```

## `run.sh` commands

| Command | What it does |
|---|---|
| `./run.sh` or `./run.sh web` | Installs if needed and starts the web interface |
| `./run.sh setup` | Creates `venv/`, (re)installs the dependencies and checks the system |
| `./run.sh check` | Checks Python, `venv/`, dependencies, `.env`, Ollama and the model; installs nothing |
| `./run.sh test` | Installs if needed and runs `pytest -q` |
| `./run.sh --ids HLR-001` | Generates the tests of stored requirements from the command line |
| `./run.sh help` | Shows the help |

Set `PYTHON` to choose the interpreter used to create `venv/`, e.g. `PYTHON=python3.12 ./run.sh setup`.

## Usage

1. Start the web interface and describe a need in the chat. The requirements are stored.
2. Ask for the tests in the chat, or run `./run.sh --ids HLR-001`.
3. Implement the step keywords in the generated `.resource` files.
4. Run the suites generated from the chat:

```bash
venv/bin/robot --outputdir output/results sandbox/robot
```

## Configuration

Optional environment variables. `run.sh` also loads them from a `.env` file in the project root.

| Variable | Default | Meaning |
|---|---|---|
| `REQS_AI_MODEL` | `gemma4:12b` | Ollama model |
| `REQS_AI_URL` | `http://localhost:11434` | Ollama address |
| `REQS_AI_TIMEOUT` | `300` | Timeout of each AI call, in seconds |
| `REQS_DB_PATH` | `reqs.db` | SQLite database of requirements and traceability |
| `REQS_OUTPUT_DIR` | `output` | Output folder of the command line |

## Robot Framework tests on request

Requirements are saved to `sandbox/requirements.md`. Tests are generated only when you ask. The
local model reads each chat message to detect that intent (Spanish, English or mixed), which adds
one AI call per message. If its answer is not valid, an error is shown and nothing is stored.
Examples of the expected behaviour:

| Chat message | Result |
|---|---|
| `Pilots need a low altitude warning.` | Requirements only |
| `Pilots need a low altitude warning. Generate the tests.` | New requirements and their tests |
| `Genera las pruebas robot para HLR-001` | Tests of that existing requirement |
| `Hazme la prueba del requisito HLR-010 sobre autopilot system` | Tests of HLR-010; the text after the ID is not a new need |
| `Genera las pruebas` | Tests of every stored requirement |

For each requirement you get `sandbox/<REQ>.feature` (Given/When/Then),
`sandbox/robot/<REQ>.robot`, `sandbox/robot/<REQ>.resource` (step stubs) and, when the context
justifies it, `sandbox/robot/<REQ>.libs.md` with proposed libraries. An existing `.feature` file
is reused; delete it to generate its scenarios again.

Scenarios are requested short (at most one `And`). Numbers and quoted texts repeated in the steps
become `*** Variables ***` of the `.robot` suite, and new step stubs receive them as arguments.
Keywords already written with a literal value in the `.resource` are kept, and their steps stay
literal.

From the command line: `./run.sh --ids HLR-001`, or `reqs-asistant --ids HLR-001` with `venv/`
activated (output in `output/features/`). The requirements must already be stored.

## Empty AI responses

If Ollama returns an empty response, the error shows the data reported by Ollama (`done_reason`,
input and output tokens) and asks the model once more to explain, in Spanish, what prevents it from
answering and what information is missing. That explanation is only indicative.

## Troubleshooting

Run `./run.sh check` first.

| Problem | Solution |
|---|---|
| Ollama does not answer | Start it with `ollama serve`, or fix `REQS_AI_URL` |
| The model is missing | `ollama pull gemma4:12b` (or the model set in `REQS_AI_MODEL`) |
| `venv/` cannot be created on Debian | `sudo apt install python3-venv` |
| `venv/` is broken | Delete it and run `./run.sh setup` |

## Development

```bash
./run.sh setup
./run.sh test
venv/bin/ruff check .
```

## License

MIT, see [LICENSE](LICENSE).
