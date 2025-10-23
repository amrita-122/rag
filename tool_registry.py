# tool_registry.py
from typing import Any, Dict
import math, re

def retrieve_tool(input_text: str, retriever) -> Dict[str, Any]:
    """
    input_text: agent-formatted instruction for retrieval
    retriever: the chroma retriever object (passed by caller)
    """
    docs = retriever.get_relevant_documents(input_text)
    return {"type":"retrieve", "result": docs}

def eval_math_tool(input_text: str) -> Dict[str, Any]:
    """
    Very limited, safe math evaluator. Only digits, +-*/() and whitespace allowed.
    """
    if re.search(r"[^0-9\+\-\*\/\(\)\.\s]", input_text):
        return {"type":"math", "result": "unsafe characters, refusing"}
    try:
        # Eval in a cleared namespace with math functions available
        allowed = {"__builtins__": None, "math": math}
        val = eval(input_text, allowed, {})
        return {"type":"math", "result": str(val)}
    except Exception as e:
        return {"type":"math", "result": f"error: {e}"}

# tool registry map
TOOLS = {
    "retrieve": retrieve_tool,
    "math": eval_math_tool,
}
