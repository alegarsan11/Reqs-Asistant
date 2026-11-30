from flask import Flask, render_template, request, jsonify
from reqs_asistant.ai.engine import OllamaEngine
from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.config import Settings
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix
import os

app = Flask(__name__, template_folder='templates')

# Inicialización de componentes (Globales para la demo)
settings = Settings.from_env()
conn = connect(settings.db_path)
repository = RequirementRepository(conn)
matrix = TraceabilityMatrix(conn, repository)
engine = OllamaEngine(
    settings.ai_model, settings.ai_base_url, settings.ai_timeout
)
module = RequirementElicitationModule(engine, repository, matrix)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    print(f"--- [WEB] Received data: {data}")
    prompt = data.get('message')
    if not prompt:
        print("--- [WEB] Error: No prompt received")
        return jsonify({"error": "No message provided"}), 400
  
    try:
        print(f"--- [WEB] Starting elicit process for: {prompt}")
        requirements = module.elicit(prompt, level="HLR")
        print(f"--- [WEB] Elicitation finished. Requirements found: {len(requirements) if requirements else 0}")
        
        response_text = "I have identified the following requirements:\n\n"
        if requirements:
            req_list = [f"- **{req.id}**: {req.title}\n  {req.text}" for req in requirements]
            response_text += "\n".join(req_list)
        else:
            response_text += "I couldn't identify any specific requirements. Could you provide more details?"
        
        print(f"--- [WEB] Returning response: {response_text}")
        return jsonify({"response": response_text})
    except Exception as e:
        print(f"--- [WEB] CRITICAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
 
def run_web_app():
    app.run(debug=True, host=settings.web_host, port=settings.web_port)

if __name__ == '__main__':
    run_web_app()
