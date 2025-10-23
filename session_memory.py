# session_memory.py
import json, os
from typing import List, Dict

SESS_DIR = "./session_mem"
os.makedirs(SESS_DIR, exist_ok=True)

def _file(session_id: str):
    return os.path.join(SESS_DIR, f"{session_id}.json")

def load_session(session_id: str) -> List[Dict]:
    try:
        with open(_file(session_id), "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

def append_message(session_id: str, role: str, content: str):
    s = load_session(session_id)
    s.append({"role": role, "content": content})
    with open(_file(session_id), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
