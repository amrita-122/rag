from pydantic import BaseModel, Field
from enum import Enum
from datetime import datetime
from typing import Optional,Any,List

class ModelName(str, Enum):
    GPT4_O = "gpt-4o"
    GPT4_O_MINI = "gpt-4o-mini"

class QueryInput(BaseModel):
    question: str
    session_id: str = Field(default=None)
    model: ModelName = Field(default=ModelName.GPT4_O_MINI)
    run_id: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    session_id: str
    model: ModelName
    # Optional metadata for agent runs
    traces: Optional[Any] = None         # arbitrary trace structure
    sources: Optional[List[Any]] = None  # list of source docs/chunks (metadata + content)
    leak_found: Optional[bool] = False
    leak_reason: Optional[str] = ""
    run_id: Optional[str] = None


class DocumentInfo(BaseModel):
    id: int
    filename: str
    upload_timestamp: datetime

class DeleteFileRequest(BaseModel):
    file_id: int