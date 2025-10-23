from dotenv import load_dotenv
import os

load_dotenv() 

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# config.py (project root)
import os, pathlib

# If you set RAG_DB_PATH, we’ll use that; else default to project-root rag_app.db
DB_PATH = os.environ.get("RAG_DB_PATH") or str(pathlib.Path(__file__).resolve().parent / "app" / "rag_app.db")

def debug_print_db():
    print("Using DB_PATH =", DB_PATH)
