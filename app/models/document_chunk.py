"""
app.models.document_chunk
=========================
A unified schema for representing a chunk of data extracted from any supported
multimodal source (PDF, DOCX, PPTX, CSV, Excel, Image).

Inherits from RetrievalObject to maintain 100% backward compatibility with existing
ingestion and graph pipelines while supporting enterprise multimodal features.
"""

from __future__ import annotations

from dataclasses import dataclass
from app.models.retrieval_object import RetrievalObject


@dataclass
class DocumentChunk(RetrievalObject):
    """Unified representation of an extracted document chunk.
    
    Inherits all properties from RetrievalObject including chunk_id, source_id,
    content, modality, graph_status, visual_uri, bounding_box, and embedding metadata.
    """
    pass
