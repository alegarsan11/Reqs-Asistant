# 2. Refine an HLR into LLRs using design information
reqs-asistant elicit design.txt --level LLR --parent HLR-001
reqs-asistant list

# 3. Generate the Gherkin feature and the Robot Framework suite of a requirement
reqs-asistant generate HLR-001

# 4a. Generate Robot Framework tests automatically from Gherkin scenarios
reqs-asistant generate-tests HLR-001

# 4. Implement the step keywords, then run the suites
# 2. Refine an HLR into LLRs using design information
reqs-asistant elicit design.txt --level LLR --parent HLR-001
reqs-asistant list
 
# 3. Generate the Gherkin feature and the Robot Framework suite of a requirement
reqs-asistant generate HLR-001
 
# 4a. Generate Robot Framework tests automatically from Gherkin scenarios
reqs-asistant generate-tests HLR-001
 
# 4. Implement the step keywords, then run the suites
reqs-asistant run              # or: reqs-asistant run HLR-001

# 5. Run the Web Interface
./run.sh web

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

From the command line: `reqs-asistant --ids HLR-001` (output in `output/features/`).

## Empty AI responses

If Ollama returns an empty response, the error shows the data reported by Ollama (`done_reason`,
input and output tokens) and asks the model once more to explain, in Spanish, what prevents it from
answering and what information is missing. That explanation is only indicative.
