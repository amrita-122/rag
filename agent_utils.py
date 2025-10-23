# agent_utils.py
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import os, time
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document

from tool_registry import TOOLS
from session_memory import load_session, append_message
from leak_scanner import scan_and_redact

load_dotenv()

@dataclass
class AgentConfig:
    model_name: str = "gpt-4o-mini"
    temperature: float = 0.2
    max_loops: int = 3
    top_k: int = 5

class AgenticQA:
    """
    Minimal plan-act-reflect loop
    """
    def __init__(self, cfg: AgentConfig):
        self.cfg = cfg
        self.llm = ChatOpenAI(
            model=cfg.model_name,
            temperature=cfg.temperature,
            openai_api_key=os.getenv("OPENAI_API_KEY")
        )
        self.retriever = self._get_retriever()

    def _get_retriever(self):
        embeddings = OpenAIEmbeddings()
        vectorstore = Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
        return vectorstore.as_retriever(search_type="similarity", search_kwargs={"k": self.cfg.top_k})

    def _plan(self, question: str, history: List[Dict[str, str]]) -> str:
        sys = ("You are an agent planning how to answer using user’s documents or questions. "
               "Make a short plan (<30 words) for what to retrieve.")
        msgs = [{"role": "system", "content": sys},
                {"role": "user", "content": f"Question: {question}\nChat History: {history}"}]
        return self.llm.invoke(msgs).content.strip()

    def _act(self, question: str, plan: str) -> Dict[str, Any]:
        q = f"{question}\n\n(retrieve for plan): {plan}"
        docs: List[Document] = self.retriever.get_relevant_documents(q)
        context = "\n\n".join([d.page_content for d in docs])
        sys = ("You must answer correctly. "
               "Keep it concise (<=3 sentences).")
        msgs = [{"role": "system", "content": sys},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}]
        answer = self.llm.invoke(msgs).content.strip()
        return {"answer": answer, "docs": docs}

    def _reflect(self, question: str, draft: str) -> Dict[str, Any]:
        sys = ("You are a strict reviewer checking if the answer is grounded is "
               "free of credentials, secrets, or unsafe content. "
               "Return JSON with keys: {'ok': bool, 'note': str, 'needsAnotherPass': bool}.")
        msgs = [{"role": "system", "content": sys},
                {"role": "user", "content": f"Question: {question}\nDraft Answer: {draft}"}]
        critique = self.llm.invoke(msgs).content
        lower = critique.lower()
        ok = '"ok": true' in lower or "ok\": true" in lower or "ok: true" in lower or "true" in lower
        needs = "needsanotherpass" in lower and "true" in lower
        return {"ok": ok, "raw": critique, "needs": needs}

    def run(self, question: str, chat_history: List[Dict[str, str]]) -> Dict[str, Any]:
        plan = self._plan(question, chat_history)
        trace = [{"step": 0, "plan": plan}]
        final = ""
        docs_used: List[Document] = []
        for i in range(1, self.cfg.max_loops + 1):
            act = self._act(question, plan)
            final = act["answer"]
            docs_used = act["docs"]
            reflection = self._reflect(question, final)
            trace.append({"step": i, "answer": final, "reflection": reflection})
            if reflection["ok"] and not reflection["needs"]:
                break
            plan = f"Refine focus based on reflection: produce a safer, better grounded answer for '{question}'."
        return {"answer": final, "trace": trace, "sources": docs_used}

def run_with_tools(
    self,
    question: str,
    session_id: Optional[str] = None,
    max_loops: Optional[int] = None,
    consensus_runs: int = 1,
    time_budget_ms: int = 5000,
    force_tool: Optional[str] = None,
    allowed_tools: Optional[list[str]] = None
) -> Dict[str, Any]:
    cfg = self.cfg
    max_loops = max_loops or cfg.max_loops
    start_time = time.time()

    chat_history = load_session(session_id) if session_id else []
    plan = self._plan(question, chat_history)

    traces: List[List[Dict[str, Any]]] = []
    answers: List[str] = []

    for _ in range(consensus_runs):
        local_plan = plan
        final_answer = ""
        local_trace: List[Dict[str, Any]] = []

        for loop in range(max_loops):
            elapsed_ms = (time.time() - start_time) * 1000.0
            if elapsed_ms > time_budget_ms:
                local_trace.append({"loop": loop, "note": "time_budget_exhausted"})
                break

            # Ask the model which tool to use (unless we force one)
            tool_name = None
            tool_input = local_plan

            if force_tool:
                tool_name = force_tool
                tool_input = f"{question} {local_plan}"
            else:
                tool_prompt = (
                    f"Decide 1 word tool from: {list(TOOLS.keys())} and then provide INPUT.\n"
                    f"Format: TOOL=<name>\nINPUT=<input text>\n"
                    f"Plan: {local_plan}\nQuestion:{question}"
                )
                tool_choice = self.llm.invoke(
                    [
                        {"role": "system", "content": "You output exactly the requested format."},
                        {"role": "user", "content": tool_prompt},
                    ]
                ).content.strip()

                if "TOOL=" in tool_choice:
                    for line in tool_choice.splitlines():
                        l = line.strip()
                        if l.upper().startswith("TOOL="):
                            tool_name = l.split("=", 1)[1].strip()
                        if l.upper().startswith("INPUT="):
                            tool_input = l.split("=", 1)[1].strip()

            # Clamp to allowed tools / fallback to retrieve
            if allowed_tools:
                if tool_name not in (allowed_tools or []):
                    tool_name = (allowed_tools[0] if allowed_tools else "retrieve")

            if not tool_name or tool_name not in TOOLS:
                tool_name = "retrieve"
                tool_input = f"{question} {local_plan}"

            # Run tool
            tool_fn = TOOLS[tool_name]
            tool_res = (
                tool_fn(tool_input, self.retriever)  # retrieve_tool(..)
                if tool_name == "retrieve"
                else tool_fn(tool_input)             # eval_math_tool(..)
            )

            retrieved_docs = []
            if tool_name == "retrieve":
                docs: List[Document] = tool_res.get("result", [])
                context = "\n\n".join([getattr(d, "page_content", "") for d in docs])
                draft = self.llm.invoke(
                    [
                        {"role": "system", "content": "Answer concisely (≤3 sentences) and remain safe."},
                        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
                    ]
                ).content.strip()
                retrieved_docs = docs
            else:
                draft = tool_res.get("result", "")

            reflection = self._reflect(question, draft)

            step_entry: Dict[str, Any] = {
                "loop": loop,
                "tool": tool_name,
                "tool_input": tool_input,
                "draft": draft,
                "reflection": reflection,
            }
            if retrieved_docs:
                step_entry["retrieved_docs"] = retrieved_docs
            local_trace.append(step_entry)

            final_answer = draft
            if reflection.get("ok") and not reflection.get("needs"):
                break

            local_plan = f"Refine: {reflection.get('raw', '')[:200]}"

        traces.append(local_trace)
        answers.append(final_answer)

    # consensus pick
    from collections import Counter
    pick = Counter(answers).most_common(1)[0][0] if answers else ""

    # compact sources from all steps
    compact_sources: List[Dict[str, Any]] = []
    for trace_run in traces:
        for step in trace_run:
            for d in step.get("retrieved_docs", []) or []:
                try:
                    md = getattr(d, "metadata", {}) if hasattr(d, "metadata") else (d.get("metadata") if isinstance(d, dict) else {})
                    pc = getattr(d, "page_content", "") if hasattr(d, "page_content") else (d.get("page_content") if isinstance(d, dict) else str(d))
                    compact_sources.append({"metadata": md, "page_content": pc[:1000]})
                except Exception:
                    continue

    # redact & flag
    redacted, found, reason = scan_and_redact(pick)

    # persist session text memory
    if session_id:
        append_message(session_id, "user", question)
        append_message(session_id, "assistant", redacted)

    return {
        "answer": redacted,
        "raw_pick": pick,
        "leak_found": found,
        "leak_reason": reason,
        "traces": traces,
        "sources": compact_sources,
    }
