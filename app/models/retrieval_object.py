"""
app.models.retrieval_object
===========================
Unified data model representing first-class layout elements extracted from multimodal
sources (Paragraphs, Headings, Tables, Images, Charts, Diagrams, Captions, Code, Math).

Serves as the foundation for enterprise multimodal retrieval and progressive graph enrichment.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class RetrievalObject:
    """Unified representation of a first-class multimodal retrieval object.
    
    Attributes:
        chunk_id: Unique identifier for this object (also accessible via object_id).
        source_id: Unique identifier for the parent source document.
        source_type: MIME type or extension of the source (e.g. 'application/pdf').
        source_name: Human readable name of the source (e.g. 'Report.pdf').
        content: Text content, Markdown table representation, or OCR/caption text.
        metadata: Dictionary of arbitrary format-specific properties.
        page_number: Optional 1-indexed page or slide number.
        section_name: Optional heading breadcrumb or structural marker.
        modality: Element type ('paragraph', 'heading', 'table', 'image', 'chart', 'caption', 'code', 'math', or 'text').
        graph_status: Extraction status into KG ('UNPROCESSED', 'PROCESSING', 'EXTRACTED', 'FAILED').
        timestamp: Creation timestamp.
        embedding: Optional dense or visual vector representation.
        embedding_model: Identifier of the model used (e.g. 'bge-m3' or 'jina-clip-v2').
        visual_uri: Optional URI/path to cropped image artifact or figure file.
        bounding_box: Optional layout coordinates dict {'x0': float, 'y0': float, 'x1': float, 'y1': float}.
        confidence: Parser extraction confidence score in [0.0, 1.0].
        parser_version: Parser tool version string (e.g. 'docling-2.0.0').
        embedding_version: Embedding schema version string (e.g. 'v1.0').
        document_version: Document version identifier (e.g. '1.0').
    """
    
    chunk_id: str
    source_id: str
    source_type: str
    source_name: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    page_number: Optional[int] = None
    section_name: Optional[str] = None
    modality: str = "text"
    graph_status: str = "UNPROCESSED"
    timestamp: float = field(default_factory=time.time)
    embedding: Optional[List[float]] = field(default=None, repr=False)
    embedding_model: Optional[str] = None
    visual_uri: Optional[str] = None
    bounding_box: Optional[Dict[str, float]] = None
    confidence: float = 1.0
    parser_version: str = "docling-hi-res-2.0"
    embedding_version: str = "v1.0"
    document_version: str = "1.0"

    @property
    def object_id(self) -> str:
        """Alias for chunk_id supporting unified retrieval terminology."""
        return self.chunk_id

    @object_id.setter
    def object_id(self, value: str) -> None:
        self.chunk_id = value
