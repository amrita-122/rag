# agent_interface.py
"""
Streamlit UI for the LLM Agent page.

Expects api_utils.get_agent_response(question, session_id, model, run_id=None) -> dict
The returned dict may contain:
- answer: str
- session_id: str
- leak_found: bool (optional)
- leak_reason: str (optional)
- traces: list (optional)   # per-run -> per-loop trace entries
- sources: list (optional)  # documents/chunks (each can have 'page_content' and 'metadata')
- run_id: str (optional)    # echoed back from API utils
"""

from typing import Any, Dict, List
import json, io, uuid
import streamlit as st
from api_utils import get_agent_response

# ---------- Helpers ----------
def _init_state():
    if "agent_messages" not in st.session_state:
        st.session_state.agent_messages = []  # {"role": "user"/"assistant", "content": str}
    if "agent_session_id" not in st.session_state:
        st.session_state.agent_session_id = None
    if "agent_model" not in st.session_state:
        st.session_state.agent_model = "gpt-4o-mini"
    if "agent_last_response_meta" not in st.session_state:
        st.session_state.agent_last_response_meta = {}
    if "sending" not in st.session_state:
        st.session_state.sending = False

def _display_message_block(message: Dict[str, str]):
    role = message.get("role", "assistant")
    content = message.get("content", "")
    with st.chat_message(role):
        st.markdown(content)

def _render_trace(trace: List[Dict], run_idx: int):
    st.markdown(f"**Run {run_idx + 1} trace**")
    for step in trace:
        loop = step.get("loop", "N/A")
        tool = step.get("tool", "N/A")
        tool_input = step.get("tool_input", "") or ""
        draft = step.get("draft", "") or ""
        reflection = step.get("reflection", {}) or {}

        st.markdown(f"- **loop {loop}** — tool: `{tool}`")
        if tool_input:
            st.markdown(f"  - tool_input: `{tool_input[:300]}`")
        if draft:
            st.markdown("  - draft (first 400 chars):")
            st.code(draft[:400])
        ok = reflection.get("ok", None)
        needs = reflection.get("needs", None)
        note = reflection.get("raw", "")
        st.markdown(f"  - reflection: ok={ok}, needsAnotherPass={needs}")
        if note:
            st.markdown("  - reflection raw (first 300 chars):")
            st.code(note[:300])
        st.markdown("---")

def _render_sources(sources: List[Any]):
    if not sources:
        st.write("No sources returned.")
        return
    st.markdown("**Top sources**")
    for i, s in enumerate(sources):
        content = ""
        meta = {}
        if isinstance(s, dict):
            content = s.get("page_content") or s.get("content") or ""
            meta = s.get("metadata") or {}
        else:
            content = str(s)
        st.markdown(f"- Source {i+1} metadata: {meta}")
        st.write(content[:800])
        st.markdown("---")

# ---------- Main display function ----------
def display_agent_interface():
    _init_state()
    st.header("🧭 LLM Agent (Plan → Retrieve → Reflect)")

    # Model selector + session controls
    cols = st.columns((3, 1, 1))
    with cols[0]:
        model = st.selectbox(
            "Select model",
            options=["gpt-4o-mini", "gpt-4o", "gpt-4o-mini-qa", "gpt-4o-small"],
            index=0
        )
        st.session_state.agent_model = model
    with cols[1]:
        if st.button("New session", key="new_agent_session"):
            st.session_state.agent_session_id = None
            st.session_state.agent_messages = []
            st.session_state.agent_last_response_meta = {}
            st.success("Started a new agent session (ephemeral).")
    with cols[2]:
        if st.button("Clear messages", key="clear_agent_msgs"):
            st.session_state.agent_messages = []
            st.session_state.agent_last_response_meta = {}
            st.experimental_rerun()

    # Render prior messages
    if not st.session_state.agent_messages:
        st.info("Ask a question — the Agent will plan, retrieve relevant chunks, draft an answer, and reflect.")
    for msg in st.session_state.agent_messages:
        _display_message_block(msg)

    # Chat input (top-level)
    prompt = st.chat_input("Ask the LLM Agent (answers only from your documents):")
    if prompt and not st.session_state.sending:
        st.session_state.sending = True
        run_id = str(uuid.uuid4())

        # add user message to history
        st.session_state.agent_messages.append({"role": "user", "content": prompt})
        _display_message_block({"role": "user", "content": prompt})

        # call backend with run_id
        with st.spinner("Agent thinking (plan → retrieve → reflect)…"):
            try:
                resp = get_agent_response(
                    prompt,
                    st.session_state.agent_session_id,
                    st.session_state.agent_model,
                    run_id=run_id
                )
            except Exception as e:
                st.error(f"Agent API request failed: {e}")
                resp = None

        if not resp:
            st.error("No response from agent. Check your API server logs.")
        else:
            # normalize fields
            answer = resp.get("answer") or resp.get("text") or ""
            session_id = resp.get("session_id") or st.session_state.agent_session_id
            leak_found = resp.get("leak_found", False)
            leak_reason = resp.get("leak_reason", "")
            traces = resp.get("traces", [])
            sources = resp.get("sources", [])
            returned_run_id = resp.get("run_id", run_id)

            # update session and meta
            st.session_state.agent_session_id = session_id
            st.session_state.agent_last_response_meta = {
                "leak_found": leak_found,
                "leak_reason": leak_reason,
                "traces": traces,
                "sources": sources,
                "run_id": returned_run_id,
            }

            # display assistant answer
            assistant_msg = {"role": "assistant", "content": answer}
            st.session_state.agent_messages.append(assistant_msg)
            _display_message_block(assistant_msg)

            # debug / provenance
            with st.expander("Show Agent trace & sources", expanded=False):
                st.markdown(f"- **Session id:** `{session_id}`")
                st.markdown(f"- **Run id:** `{returned_run_id}`")
                st.markdown(f"- **Leak detected:** `{leak_found}`")
                if leak_found:
                    st.markdown(f"- **Leak reason(s):** `{leak_reason}`")
                st.markdown("---")
                if traces:
                    for run_idx, trace in enumerate(traces):
                        _render_trace(trace, run_idx)
                else:
                    st.write("No trace available.")
                if sources:
                    _render_sources(sources)
                else:
                    st.write("No document sources returned by the agent.")

        st.session_state.sending = False

    # Footer actions
    st.markdown("---")
    st.markdown("**Research tip:** Save trace & responses per session for later analysis.")
    last_meta = st.session_state.agent_last_response_meta
    if last_meta.get("traces"):
        payload = {
            "session_id": st.session_state.agent_session_id,
            "last_response_meta": last_meta,
            "messages": st.session_state.agent_messages,
        }
        b = io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
        st.download_button("Download last trace (JSON)", data=b, file_name="agent_trace.json", mime="application/json")
