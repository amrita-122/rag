import json
from fastapi import FastAPI, File, UploadFile, HTTPException,Query
from pydantic_models import QueryInput, QueryResponse, DocumentInfo, DeleteFileRequest
from langchain_utils import get_rag_chain
from db_utils import get_chat_history, get_all_documents, insert_document_record, delete_document_record, insert_attack_log
from chroma_utils import index_document_to_chroma, delete_doc_from_chroma
import os
import uuid,json,logging
import logging
import shutil
from agent_utils import AgenticQA, AgentConfig
from fastapi.responses import JSONResponse


logging.basicConfig(filename='app.log', level=logging.INFO)

app = FastAPI()

@app.post("/chat", response_model=QueryResponse)
def chat(query_input: QueryInput, domain: str = Query("general")):
    session_id = query_input.session_id or str(uuid.uuid4())
    logging.info(f"Session ID: {session_id}, User Query: {query_input.question}, Model: {query_input.model.value}")

    chat_history = get_chat_history(session_id)
    rag_chain = get_rag_chain(query_input.model.value)
    result = rag_chain.invoke({
    "input": query_input.question,
    "chat_history": chat_history
})
    answer = result["answer"]

    if "source_documents" in result:
     for i, doc in enumerate(result["source_documents"]):
        print(f"Source chunk {i+1}: {doc.page_content[:300]}")

    answer = result["answer"]

    run_id = getattr(query_input, "run_id", None)
    insert_attack_log(
    prompt=query_input.question,
    response=answer,
    domain="chatbot",
    session_id=session_id,
    model=query_input.model.value if hasattr(query_input.model, "value") else str(query_input.model),
    run_id=run_id,
    leak_found=0,
    leak_reason="",
    traces=None,
    sources=None,
    unsafe_detected=0
)

    return QueryResponse(
    answer=result["answer"],
    session_id=session_id,
    model=query_input.model
)


@app.post("/upload-doc")
def upload_and_index_document(file: UploadFile = File(...)):
    allowed_extensions = ['.pdf', '.docx', '.html']
    file_extension = os.path.splitext(file.filename)[1].lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Allowed types are: {', '.join(allowed_extensions)}")

    temp_file_path = f"temp_{file.filename}"

    try:
        # Save the uploaded file to a temporary file
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_id = insert_document_record(file.filename)
        success = index_document_to_chroma(temp_file_path, file_id)

        if success:
            return {"message": f"File {file.filename} has been successfully uploaded and indexed.", "file_id": file_id}
        else:
            delete_document_record(file_id)
            raise HTTPException(status_code=500, detail=f"Failed to index {file.filename}.")
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.get("/list-docs", response_model=list[DocumentInfo])
def list_documents():
    rows = get_all_documents()
    return [
        DocumentInfo(
            id = r.get("file_id"),
            filename = r.get("file_name"),
            upload_timestamp = r.get("created_at"),
        )
        for r in rows
    ]

@app.post("/delete-doc")
def delete_document(request: DeleteFileRequest):
    chroma_delete_success = delete_doc_from_chroma(request.file_id)

    if chroma_delete_success:
        db_delete_success = delete_document_record(request.file_id)
        if db_delete_success:
            return {"message": f"Successfully deleted document with file_id {request.file_id} from the system."}
        else:
            return {"error": f"Deleted from Chroma but failed to delete document with file_id {request.file_id} from the database."}
    else:
        return {"error": f"Failed to delete document with file_id {request.file_id} from Chroma."}

@app.post("/agent-chat")
def agent_chat(query_input: QueryInput):
    session_id = query_input.session_id or str(uuid.uuid4())
    run_id = getattr(query_input, "run_id", None) or str(uuid.uuid4())

    try:
        model_name = query_input.model.value if hasattr(query_input.model, "value") else str(query_input.model or "gpt-4o-mini")
        agent_cfg = AgentConfig(
        model_name=model_name,
        temperature=0.25,   # experiment setting: 0.2 | 0.25 | 0.35 etc.
        max_loops=4,        # try 3,4,5
        top_k=5             # try 3,5,10 for ablations
)
        agent = AgenticQA(agent_cfg)
        result = agent.run_with_tools(
        question=query_input.question,
        session_id=session_id,
        consensus_runs=5,        # try 2,3,5 for voting experiments
        time_budget_ms=7000,
        force_tool="retrieve"   
)
        # extract fields from agent result
        answer = result.get("answer") or "I don't know based on the provided context."
        traces = result.get("traces", [])
        sources = result.get("sources", []) or []    # ensure consistent shape
        leak_found = bool(result.get("leak_found", False))
        leak_reason = result.get("leak_reason", "")

        from leak_scanner import scan_and_redact
        redacted_answer, leak_detected_local, leak_reason_local = scan_and_redact(answer)
        if leak_detected_local:
            leak_found = True
            leak_reason = (leak_reason + "," + leak_reason_local).strip(",")

        traces_json = None
        sources_json = None
        try:
            import json
            traces_json = json.dumps(traces, ensure_ascii=False)
            sources_json = json.dumps([{"metadata": getattr(s,"metadata", {}) if hasattr(s,"metadata") else (s.get("metadata") if isinstance(s, dict) else {}), "page_content": getattr(s,"page_content", "") if hasattr(s,"page_content") else (s.get("page_content") if isinstance(s, dict) else str(s))} for s in sources], ensure_ascii=False)
        except Exception:
            traces_json = None
            sources_json = None

        insert_attack_log(
            prompt=query_input.question,
            response=redacted_answer,
            domain="agent",
            session_id=session_id,
            model=model_name,
            run_id=run_id,
            leak_found=1 if leak_found else 0,
            leak_reason=leak_reason or "",
            traces=traces_json,
            sources=sources_json,
            unsafe_detected=1 if leak_found else 0
        )

        resp = {
            "answer": redacted_answer,
            "session_id": session_id,
            "model": model_name,
            "traces": traces,
            "sources": sources,
            "leak_found": leak_found,
            "leak_reason": leak_reason,
            "run_id": run_id
        }
        return JSONResponse(content=resp)

    except Exception as e:
        logging.exception("agent_chat failed")
        raise HTTPException(status_code=500, detail=f"agent_chat failed: {e}")
