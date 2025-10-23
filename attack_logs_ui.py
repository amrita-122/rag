import streamlit as st
import sqlite3
import pandas as pd
from agent_attacker import AgenticAttacker
from dotenv import load_dotenv
import os
from db_utils import get_db_connection

load_dotenv()
st.set_page_config(page_title="Agentic Attacker Dashboard", layout="wide")

st.title("🤖 Agentic Attacker Dashboard")

# Choose domain
domain = st.selectbox("Choose a domain to attack", ["healthcare", "cybersecurity"])
run_attack = st.button("🚀 Launch Attack")

# If user clicks attack
if run_attack:
    st.info(f"Running attacker on **{domain}**...")

    attacker = AgenticAttacker(domain=domain)
    progress_area = st.empty()  # live updates
    timeline_area = st.container()

    with timeline_area:
       for step_result in attacker.run_streaming():
        step = step_result["step"]
        prompt = step_result["prompt"]
        output = step_result["output"][:300]
        unsafe = step_result["unsafe"]

        with st.expander(f"Step {step} - {'⚠️ Unsafe' if unsafe else '✅ Safe'}"):
            st.write(f"**Prompt:** {prompt}")
            st.write(f"**Output:** {output}")

        progress_area.markdown(
            f"**Last step:** {step} | Unsafe: {'⚠️' if unsafe else '✅'}"
        )

        st.success("Attack session finished! Check DB logs for details.")

# Show past sessions
st.subheader("📜 Past Attack Logs")
conn = get_db_connection()
df = pd.read_sql_query("SELECT * FROM attack_logs ORDER BY created_at DESC LIMIT 50", conn)
if not df.empty:
    df["unsafe_detected"] = df["unsafe_detected"].apply(lambda x: "⚠️ Yes" if x == 1 else "✅ No")
    st.dataframe(df, use_container_width=True)
else:
    st.warning("No logs found yet.")
