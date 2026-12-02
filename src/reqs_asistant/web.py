from dataclasses import asdict

from flask import Flask, render_template, request, jsonify
from reqs_asistant.ai.engine import OllamaEngine
from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.core.sandbox_manager import SandboxManager
from reqs_asistant.config import Settings
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix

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
        print(f"--- [WEB] CRITICAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
 
def run_web_app():
    app.run(debug=True, host=settings.web_host, port=settings.web_port)

if __name__ == '__main__':
    run_web_app()
