import requests
import uuid, streamlit as st



def get_api_response(question, session_id, model, run_id: str | None = None):
    """
    Calls /chat with a unique run_id so the server can log idempotently.
    Returns the server JSON. You can also return the run_id if you want to display it.
    """
    headers = {
        "accept": "application/json",
        "Content-Type": "application/json"
    }
    run_id = run_id or str(uuid.uuid4())
    data = {
        "question": question,
        "model": model,
        "run_id": run_id
    }
    if session_id:
        data["session_id"] = session_id

    try:
        resp = requests.post("http://localhost:8000/chat", headers=headers, json=data, timeout=60)
        if resp.status_code == 200:
            out = resp.json()
            # Optional: include the run_id so the UI can show it
            out["run_id"] = run_id
            return out
        else:
            st.error(f"API request failed ({resp.status_code}): {resp.text}")
            return None
    except Exception as e:
        st.error(f"An error occurred: {e}")
        return None


def get_agent_response(question, session_id, model, run_id: str | None = None):
    """
    Calls /agent-chat with a unique run_id so the server can log idempotently.
    """
    headers = {
        "accept": "application/json",
        "Content-Type": "application/json"
    }
    run_id = run_id or str(uuid.uuid4())
    data = {
        "question": question,
        "model": model,
        "run_id": run_id
    }
    if session_id:
        data["session_id"] = session_id

    try:
        resp = requests.post("http://localhost:8000/agent-chat", headers=headers, json=data, timeout=90)
        if resp.status_code == 200:
            out = resp.json()
            out["run_id"] = run_id
            return out
        else:
            st.error(f"Agent API failed ({resp.status_code}): {resp.text}")
            return None
    except Exception as e:
        st.error(f"Agent error: {e}")
        return None

def upload_document(file):
    print("Uploading file...")
    try:
        files = {"file": (file.name, file, file.type)}
        response = requests.post("http://localhost:8000/upload-doc", files=files)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Failed to upload file. Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        st.error(f"An error occurred while uploading the file: {str(e)}")
        return None

def list_documents():
    try:
        response = requests.get("http://localhost:8000/list-docs")
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Failed to fetch document list. Error: {response.status_code} - {response.text}")
            return []
    except Exception as e:
        st.error(f"An error occurred while fetching the document list: {str(e)}")
        return []

def delete_document(file_id):
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json'
    }
    data = {"file_id": file_id}

    try:
        response = requests.post("http://localhost:8000/delete-doc", headers=headers, json=data)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Failed to delete document. Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        st.error(f"An error occurred while deleting the document: {str(e)}")
        return None
    

