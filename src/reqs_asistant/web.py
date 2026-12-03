import logging
from dataclasses import asdict

from flask import Flask, jsonify, render_template, request

from reqs_asistant.ai.engine import OllamaEngine
from reqs_asistant.config import Settings
from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.core.kpis import ea_kpis, local_kpis
from reqs_asistant.core.requirement_validator import RequirementValidator
from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.core.standard_assistant import StandardAssistant
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix

logger = logging.getLogger(__name__)
app = Flask(__name__, template_folder='templates')
MAX_PREVIEW_BYTES = 200_000

# Inicialización de componentes (Globales para la demo)
settings = Settings.from_env()
conn = connect(settings.db_path)
repository = RequirementRepository(conn)
matrix = TraceabilityMatrix(conn, repository)
engine = OllamaEngine(
    settings.ai_model, settings.ai_base_url, settings.ai_timeout
)
sandbox = SandboxManager()
module = RequirementElicitationModule(engine, repository, matrix, sandbox)
validator = RequirementValidator(engine)
assistant = StandardAssistant(engine, settings.standard_path)

@app.route('/')
def index():
    return render_template('chat.html')


def _sandbox_files():
    """Map relative name -> path for every file that really lives inside the sandbox."""
    root = sandbox.base_dir.resolve()
    return {
        path.relative_to(root).as_posix(): path
        for path in sorted(root.rglob('*'))
        if path.is_file() and path.resolve().is_relative_to(root)
    }


@app.route('/api/files')
def list_files():
    files = [
        {"name": name, "size": path.stat().st_size, "modified": path.stat().st_mtime}
        for name, path in _sandbox_files().items()
    ]
    return jsonify({"files": files})


@app.route('/api/files/<path:name>')
def read_file(name):
    # Only names found by listing the sandbox are served, so '..' cannot escape it.
    path = _sandbox_files().get(name)
    if path is None:
        return jsonify({"error": "File not found"}), 404
    with path.open('rb') as handle:
        content = handle.read(MAX_PREVIEW_BYTES + 1)
    return jsonify({
        "name": name,
        "content": content[:MAX_PREVIEW_BYTES].decode('utf-8', 'replace'),
        "truncated": len(content) > MAX_PREVIEW_BYTES,
    })

@app.route('/api/kpis')
def kpis():
    source = request.args.get('source', 'local')
    if source not in ('local', 'ea'):
        return jsonify({"error": "Source must be local or ea"}), 400
    if source == 'ea' and settings.ea_path is None:
        message = "Enterprise Architect is not configured: set REQS_EA_PATH and restart."
        return jsonify({"error": message}), 404
    try:
        if source == 'ea':
            return jsonify(ea_kpis(settings.ea_path))
        return jsonify(local_kpis(repository, matrix))
    except ReqsAsistantError as e:
        return jsonify({"error": str(e)}), 502


@app.route('/validate', methods=['POST'])
def validate():
    data = request.get_json(silent=True) or {}
    text = str(data.get('text') or '').strip()
    level = str(data.get('level') or 'HLR').upper()
    if not text:
        return jsonify({"error": "No requirement provided"}), 400
    if level not in ('HLR', 'LLR'):
        return jsonify({"error": "Level must be HLR or LLR"}), 400

    try:
        return jsonify(asdict(validator.validate(text, level)))
    except ReqsAsistantError as e:
        return jsonify({"error": str(e)}), 502
    except Exception as e:
        logger.exception("--- [WEB] CRITICAL ERROR")
        return jsonify({"error": str(e)}), 500


@app.route('/ask', methods=['POST'])
def ask():
    data = request.get_json(silent=True) or {}
    question = str(data.get('question') or '').strip()
    if not question:
        return jsonify({"error": "No question provided"}), 400

    try:
        return jsonify(asdict(assistant.ask(question)))
    except ReqsAsistantError as e:
        return jsonify({"error": str(e)}), 502
    except Exception as e:
        logger.exception("--- [WEB] CRITICAL ERROR")
        return jsonify({"error": str(e)}), 500


@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get('message') or '').strip()
    if not prompt:
        return jsonify({"error": "No message provided"}), 400

    try:
        outcome = module.handle(prompt)
        requirements = outcome.requirements
        response = f"I have identified {len(requirements)} requirement(s):"
        if outcome.suites:
            names = [path.relative_to(sandbox.base_dir).as_posix() for path in outcome.suites]
            response = (
                f"Robot Framework tests generated: {', '.join(names)}\n"
                "Gherkin features and proposed libraries (*.libs.md) are in the files list."
            )
        return jsonify({
            "response": response,
            "requirements": [asdict(req) for req in requirements],
        })
    except ReqsAsistantError as e:
        return jsonify({"error": str(e)}), 502
    except Exception as e:
        logger.exception("--- [WEB] CRITICAL ERROR")
        return jsonify({"error": str(e)}), 500
 
def run_web_app():
    app.run(debug=True, host=settings.web_host, port=settings.web_port)

if __name__ == '__main__':
    run_web_app()
