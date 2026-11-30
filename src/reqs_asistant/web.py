import streamlit as st
from reqs_asistant.ai.engine import OllamaEngine
from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.config import Settings
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix

st.set_page_config(page_title="Reqs-Asistant Chatbot", layout="wide")

def run_web_app():
    st.title("🤖 Requirements Elicitation Chatbot")
    st.write("Iterate on requirements with the AI engine.")

    settings = Settings.from_env()
    conn = connect(settings.db_path)
    repository = RequirementRepository(conn)
    matrix = TraceabilityMatrix(conn, repository)
    
    engine = OllamaEngine(
        settings.ai_model, settings.ai_base_url, settings.ai_timeout
    )
    
    module = RequirementElicitationModule(engine, repository, matrix)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Describe the requirements or ask for clarification:"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                requirements = module.elicit(prompt, level="HLR")
                
                response_text = "I have identified the following requirements:\n\n"
                if requirements:
                    for req in requirements:
                        response_text += f"- **{req.id}**: {req.title}\n"
                else:
                    response_text += "I couldn't identify any specific requirements. Could you provide more details?"
                
                st.markdown(response_text)
                st.session_state.messages.append({"role": "assistant", "content": response_text})
