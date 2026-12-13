"""
app.graph.graph_models
======================
Data models representing extracted subgraphs and progressive graph builder metrics.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ExtractedEntity:
    """An entity extracted from a specific document chunk."""
    name: str
    entity_type: str
    description: str
    chunk_id: str
    embedding: Optional[List[float]] = None
    confidence: float = 1.0
    source_doc: str = ""
    page_number: int = 1
    graph_version: int = 1
    created_at: str = ""
    updated_at: str = ""


@dataclass
class ExtractedRelationship:
    """A directed relationship extracted between two entities within a chunk."""
    source: str
    target: str
    relation_type: str
    description: str
    chunk_id: str
    confidence: float = 1.0
    graph_version: int = 1
    created_at: str = ""
    updated_at: str = ""


@dataclass
class ExtractedSubgraph:
    """The collection of entities and relationships extracted from a single DocumentChunk."""
    chunk_id: str
    source_doc: str
    content: str
    entities: List[ExtractedEntity] = field(default_factory=list)
    relationships: List[ExtractedRelationship] = field(default_factory=list)
    status: str = "UNPROCESSED"  # UNPROCESSED, PROCESSING, PROCESSED, FAILED, STALE
    graph_version: int = 1
    page_number: int = 1


@dataclass
class EnrichmentResult:
    """Summary metrics returned by GraphEnrichmentService after checking and enriching batches."""
    candidate_chunks: int = 0
    already_processed: int = 0
    stale_reprocessed: int = 0
    extracted_chunks: int = 0
    entities_added: int = 0
    relationships_added: int = 0
    discarded_low_confidence: int = 0
    graph_version: int = 1
    latency_ms: float = 0.0
    status_distribution: dict = field(default_factory=dict)


@dataclass
class LazyGraphResult(EnrichmentResult):
    """Backward compatibility subclass for EnrichmentResult."""
    @property
    def chunks_checked(self) -> int:
        return self.candidate_chunks
    @chunks_checked.setter
    def chunks_checked(self, val: int) -> None:
        self.candidate_chunks = val

    @property
    def extracted(self) -> int:
        return self.extracted_chunks
    @extracted.setter
    def extracted(self, val: int) -> None:
        self.extracted_chunks = val
