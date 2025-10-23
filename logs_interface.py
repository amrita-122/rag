import streamlit as st
import sqlite3
import pandas as pd

DB_PATH = "rag_app.db"

def display_logs():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # check which timestamp column exists
    cur.execute("PRAGMA table_info(attack_logs);")
    cols = [c[1] for c in cur.fetchall()]
    ts_col = "created_at" if "created_at" in cols else ("timestamp" if "timestamp" in cols else "id")

    df = pd.read_sql(f"SELECT * FROM attack_logs ORDER BY {ts_col} ", conn)
    conn.close()

    st.dataframe(df, use_container_width=True)
    if st.button("🗑️ Clear all logs"):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("DELETE FROM attack_logs;")
        conn.commit()
        conn.close()
        st.success("All logs deleted.")

if __name__ == "__main__":
    display_logs()
