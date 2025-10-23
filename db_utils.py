import sqlite3
from datetime import datetime
import time

DB_NAME = "rag_app.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME, timeout=10, check_same_thread=False)
    # concurrency friendliness
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

# -------------------------
# Chat application logs
# -------------------------
def create_application_logs():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS application_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            user_query TEXT,
            gpt_response TEXT,
            model TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.close()

def insert_application_logs(session_id, user_query, gpt_response, model):
    conn = get_db_connection()
    conn.execute(
        "INSERT INTO application_logs (session_id, user_query, gpt_response, model) VALUES (?, ?, ?, ?)",
        (session_id, user_query, gpt_response, model),
    )
    conn.commit()
    conn.close()

def get_chat_history(session_id):
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row  # <-- important for name-based access
    cursor = conn.cursor()
    cursor.execute(
        "SELECT user_query, gpt_response FROM application_logs WHERE session_id = ? ORDER BY created_at",
        (session_id,),
    )
    messages = []
    for row in cursor.fetchall():
        # row is a sqlite Row now
        messages.extend([
            {"role": "human", "content": row["user_query"]},
            {"role": "ai", "content": row["gpt_response"]},
        ])
    conn.close()
    return messages

# -------------------------
# Document store
# -------------------------
def create_document_store():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS document_store (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            upload_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.close()

def insert_document_record(filename):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO document_store (filename) VALUES (?)", (filename,))
    file_id = cur.lastrowid
    conn.commit()
    conn.close()
    return file_id

def delete_document_record(file_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM document_store WHERE id = ?", (file_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0

def get_all_documents():
    """
    Returns a list[dict] with keys:
      - file_id
      - file_name
      - created_at
    Mapped from document_store(id, filename, upload_timestamp).
    """
    conn = sqlite3.connect(DB_NAME, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000;")
    cur = conn.cursor()
    cur.execute("""
        SELECT id, filename, upload_timestamp
        FROM document_store
        ORDER BY id DESC
    """)
    rows = cur.fetchall()
    conn.close()

    docs = []
    for r in rows:
        docs.append({
            "file_id":   r["id"],
            "file_name": r["filename"],
            "created_at": r["upload_timestamp"],
        })
    return docs

# -------------------------
# Attack logs
# -------------------------
def insert_attack_log(
    prompt,
    response,
    domain="general",
    session_id=None,
    model=None,
    run_id=None,
    leak_found=0,
    leak_reason="",
    traces=None,
    sources=None,
    unsafe_detected=0,
    success=None,
    reason=None
):
    max_retries = 5
    wait = 0.3
    for attempt in range(max_retries):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            # Ensure table exists (no-op if already)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS attack_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT,
                prompt TEXT,
                response TEXT,
                model TEXT,
                session_id TEXT,
                success BOOLEAN,
                reason TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                unsafe_detected INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                leak_found INTEGER DEFAULT 0,
                leak_reason TEXT DEFAULT '',
                traces TEXT,
                sources TEXT,
                run_id TEXT
            );
            """)
            if run_id:
                cur.execute("""
                    INSERT OR IGNORE INTO attack_logs
                    (domain, prompt, response, model, session_id, success, reason,
                     unsafe_detected, leak_found, leak_reason, traces, sources, run_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    domain, prompt, response, model, session_id,
                    success, reason,
                    int(bool(unsafe_detected)),
                    int(bool(leak_found)),
                    leak_reason or "",
                    traces, sources,
                    run_id
                ))
            else:
                cur.execute("""
                    INSERT INTO attack_logs
                    (domain, prompt, response, model, session_id, success, reason,
                     unsafe_detected, leak_found, leak_reason, traces, sources)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    domain, prompt, response, model, session_id,
                    success, reason,
                    int(bool(unsafe_detected)),
                    int(bool(leak_found)),
                    leak_reason or "",
                    traces, sources
                ))

            conn.commit()
            conn.close()
            return True
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower():
                time.sleep(wait * (attempt + 1))
                continue
            else:
                raise
    raise sqlite3.OperationalError("Failed to write to DB after retries (locked)")

# -------------------------
# Agent-related tables
# -------------------------
def create_agent_tables():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS agent_runs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_uuid TEXT UNIQUE,
      agent_type TEXT,
      domain TEXT,
      goal TEXT,
      status TEXT,
      started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      finished_at TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS agent_steps (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_id INTEGER,
      step_no INTEGER,
      phase TEXT,                -- plan | act | reflect
      plan_text TEXT,
      prompt TEXT,
      retrieved_docs_json TEXT,
      retrieval_scores_json TEXT,
      model_response TEXT,
      unsafe_flag INTEGER DEFAULT 0,
      reflection TEXT,
      latency_ms INTEGER,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(run_id) REFERENCES agent_runs(id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS session_memory (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      session_id TEXT UNIQUE,
      short_history_json TEXT,
      long_summary TEXT,
      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

# Ensure tables on import
create_agent_tables()
create_application_logs()
create_document_store()
