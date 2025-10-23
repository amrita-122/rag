# streamlit_app.py
import streamlit as st
from sidebar import display_sidebar
from chat_interface import display_chat_interface
from agent_interface import display_agent_interface
from logs_interface import display_logs  # ← add this

st.set_page_config(page_title="LangChain RAG — Chatbot, LLM Agent, Logs", page_icon="💬")
st.title("Langchain RAG — Chatbot, LLM Agent & Logs")

# --- Session state (init once) ---
if "messages" not in st.session_state:            # Chatbot messages
    st.session_state.messages = []
if "agent_messages" not in st.session_state:      # Agent messages
    st.session_state.agent_messages = []
if "session_id" not in st.session_state:          # backend conversation/session id
    st.session_state.session_id = None
if "model" not in st.session_state:               # default model
    st.session_state.model = "gpt-4o-mini"

# Sidebar (uploader, model picker, etc.)
display_sidebar()  # ensure this doesn't reset session_id/model unexpectedly

# Top-level mode switch (keep chat_input at top level pages)
mode = st.radio("Mode", ["💬 Chatbot", "🧭 LLM Agent", "📜 Logs"], horizontal=True)

if mode == "💬 Chatbot":
    display_chat_interface()

elif mode == "🧭 LLM Agent":
    display_agent_interface()

else:  # "📜 Logs"
    # No chat_input here — just a table, filters, and download
    display_logs()
