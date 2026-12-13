from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class QueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None

class CitationSchema(BaseModel):
    source_document: str
    source_text: str
    confidence: float
    reasoning_path: List[str]

class QueryResponse(BaseModel):
    answer: str
    citations: List[CitationSchema]
    execution_trace: List[str]
    latency_ms: Dict[str, float]
    selected_tools: List[str]
    query_type: str
