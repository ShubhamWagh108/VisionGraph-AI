"""
app.graph.lazy_graph_builder
============================
Backward-compatibility wrapper around GraphEnrichmentService.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from app.graph.graph_enrichment_service import GraphEnrichmentService
from app.graph.graph_extraction_service import GraphExtractionService
from app.graph.graph_models import ExtractedSubgraph, LazyGraphResult
from app.graph.graph_pipeline import GraphPipeline
from app.models.retrieval_result import RetrievalResult
from app.utils.logger import get_logger

log = get_logger(__name__)


class LazyGraphBuilder:
    """Orchestrates on-demand graph construction for top retrieved document chunks.

    Backward compatibility wrapper delegating to :class:`GraphEnrichmentService`.
    """

    def __init__(
        self,
        extractor: Optional[GraphExtractionService] = None,
        pipeline: Optional[GraphPipeline] = None,
    ) -> None:
        self._extractor = extractor or GraphExtractionService()
        self._pipeline = pipeline or GraphPipeline()
        self._service = GraphEnrichmentService(extractor=self._extractor, pipeline=self._pipeline)

    def mark_processed(self, chunk_ids: List[str], status: str = "PROCESSED") -> None:
        """Update graph_status for given chunks in Neo4j."""
        try:
            self._pipeline.update_chunk_status(chunk_ids, status)
        except Exception as exc:
            log.warning("LazyGraphBuilder failed to mark processed: %s", exc)

    def build_subgraph(self, subgraph: ExtractedSubgraph) -> Tuple[int, int]:
        """Write extracted entities and relationships into Neo4j graph using idempotent MERGE."""
        try:
            return self._pipeline.upsert_subgraph(subgraph)
        except Exception as exc:
            log.warning("LazyGraphBuilder failed to build subgraph: %s", exc)
            return 0, 0

    def extract_missing_chunks(self, chunks: List[RetrievalResult]) -> List[ExtractedSubgraph]:
        """Extract subgraphs for a list of unprocessed chunks."""
        subgraphs: List[ExtractedSubgraph] = []
        for c in chunks:
            chunk_id = c.entity
            content = c.source_chunk or c.description or ""
            source_doc = c.source_doc or "unknown_doc"
            page = int(getattr(c, "page_number", 1) or 1)

            self.mark_processed([chunk_id], status="PROCESSING")
            subgraph = self._extractor.extract_from_chunk(chunk_id, content, source_doc, page)

            if subgraph.status == "PROCESSED":
                self.build_subgraph(subgraph)
                self.mark_processed([chunk_id], status="PROCESSED")
            else:
                self.mark_processed([chunk_id], status="FAILED")

            subgraphs.append(subgraph)
        return subgraphs

    def ensure_graph_for_chunks(
        self,
        chunks: List[RetrievalResult],
        trace: Optional[List[str]] = None,
    ) -> LazyGraphResult:
        """Verify graph processing status for top chunks and extract missing ones on demand."""
        res = self._service.enrich_chunks(chunks, trace=trace)
        return LazyGraphResult(
            candidate_chunks=res.candidate_chunks,
            already_processed=res.already_processed,
            stale_reprocessed=res.stale_reprocessed,
            extracted_chunks=res.extracted_chunks,
            entities_added=res.entities_added,
            relationships_added=res.relationships_added,
            discarded_low_confidence=res.discarded_low_confidence,
            graph_version=res.graph_version,
            latency_ms=res.latency_ms,
            status_distribution=res.status_distribution,
        )
