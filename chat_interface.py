# chat_interface.py
import uuid
import streamlit as st
from api_utils import get_api_response

def display_chat_interface():
    # Ensure keys
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "model" not in st.session_state:
        st.session_state.model = "gpt-4o-mini"
    if "sending" not in st.session_state:
        st.session_state.sending = False

    # Render prior messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Input (top-level only)
    prompt = st.chat_input("Ask the Chatbot (answers only from your documents):")
    if prompt and not st.session_state.sending:
        st.session_state.sending = True
        run_id = str(uuid.uuid4())

        # show user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # call backend with run_id
        with st.spinner("Thinking…"):
            resp = get_api_response(prompt, st.session_state.session_id, st.session_state.model, run_id=run_id)

        if resp:
            st.session_state.session_id = resp.get("session_id", st.session_state.session_id)
            answer = resp.get("answer", "")
            st.session_state.messages.append({"role": "assistant", "content": answer})
            with st.chat_message("assistant"):
                st.markdown(answer)
        else:
            st.error("Chat API failed. Please try again.")

        st.session_state.sending = False
