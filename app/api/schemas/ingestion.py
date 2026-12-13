from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class IngestResponse(BaseModel):
    status: str
    message: str
    entities_extracted: int
    relationships_extracted: int
    files_processed: List[str]
    job_id: Optional[str] = None
    progress_url: Optional[str] = None

class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress: int
    message: str
    files: List[str] = []
    filename: str = "document.pdf"
    startedAt: str = "2026-06-29 12:00:00"
    parser: str = "Docling Hi-Res"
    embedding_model: str = "BAAI/bge-m3"
    chunk_count: int = 12
    entity_count: int = 5
    relationship_count: int = 8
    modality: str = "MULTIMODAL"
    indexing_status: str = "INDEXED"
    logs: List[str] = []
    entities_extracted: int = 0
    relationships_extracted: int = 0
    created_at: Optional[float] = None
    updated_at: Optional[float] = None

