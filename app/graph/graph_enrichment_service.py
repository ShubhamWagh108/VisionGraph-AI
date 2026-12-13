"""
app.graph.graph_enrichment_service
==================================
Production-grade Graph Enrichment orchestration service separating extraction orchestration
from graph retrieval.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from app.graph.graph_extraction_service import GraphExtractionService
from app.graph.graph_models import EnrichmentResult, ExtractedSubgraph
from app.graph.graph_pipeline import GraphPipeline
from app.models.retrieval_result import RetrievalResult
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class GraphEnrichmentService:
    """Orchestrates batch graph enrichment for candidate retrieval chunks."""

    def __init__(
        self,
        extractor: Optional[GraphExtractionService] = None,
        pipeline: Optional[GraphPipeline] = None,
    ) -> None:
        self._extractor = extractor or GraphExtractionService()
        self._pipeline = pipeline or GraphPipeline()

    def enrich_chunks(
        self,
        chunks: List[RetrievalResult],
        trace: Optional[List[str]] = None,
    ) -> EnrichmentResult:
        """Inspect candidate chunks, batch extract missing/stale subgraphs, filter by confidence, and sync Neo4j."""
        t0 = time.perf_counter()

        unique_map: Dict[str, RetrievalResult] = {}
        for c in chunks:
            if c.entity and c.entity not in unique_map:
                unique_map[c.entity] = c

        chunk_ids = list(unique_map.keys())
        result = EnrichmentResult(
            candidate_chunks=len(chunk_ids),
            graph_version=_cfg.graph_schema_version,
        )

        if not chunk_ids:
            if trace is not None:
                trace.append(self._format_trace(result))
            return result

        statuses: Dict[str, str] = {}
        try:
            statuses = self._pipeline.get_chunk_statuses(chunk_ids)
        except Exception as exc:
            log.warning("GraphEnrichmentService failed to fetch statuses: %s", exc)

        to_enrich: List[RetrievalResult] = []
        status_dist: Dict[str, int] = {}

        for cid, cobj in unique_map.items():
            status = statuses.get(cid, "UNPROCESSED")
            status_dist[status] = status_dist.get(status, 0) + 1

            if status == "PROCESSED":
                result.already_processed += 1
            elif status == "STALE":
                result.stale_reprocessed += 1
                to_enrich.append(cobj)
            elif status in ("UNPROCESSED", "FAILED", "PROCESSING"):
                to_enrich.append(cobj)

        result.status_distribution = status_dist

        if to_enrich:
            to_enrich_ids = [c.entity for c in to_enrich]
            self._pipeline.update_chunk_status(to_enrich_ids, "PROCESSING")

            try:
                subgraphs = self._extractor.extract_batch(to_enrich)
            except Exception as exc:
                log.warning("GraphEnrichmentService batch extraction failed: %s", exc)
                self._pipeline.update_chunk_status(to_enrich_ids, "FAILED")
                subgraphs = []

            processed_ids = []
            failed_ids = []

            for sub in subgraphs:
                # Count discarded items below confidence threshold
                total_entities = len(sub.entities)
                total_rels = len(sub.relationships)
                valid_entities = [e for e in sub.entities if getattr(e, "confidence", 1.0) >= _cfg.graph_confidence_threshold]
                valid_rels = [r for r in sub.relationships if getattr(r, "confidence", 1.0) >= _cfg.graph_confidence_threshold]

                discarded = (total_entities - len(valid_entities)) + (total_rels - len(valid_rels))
                result.discarded_low_confidence += discarded

                sub.entities = valid_entities
                sub.relationships = valid_rels

                if sub.status == "PROCESSED":
                    try:
                        e_add, r_add = self._pipeline.upsert_subgraph(sub)
                        result.entities_added += e_add
                        result.relationships_added += r_add
                        processed_ids.append(sub.chunk_id)
                        result.extracted_chunks += 1
                    except Exception as ups_exc:
                        log.warning("Upsert failed for chunk '%s': %s", sub.chunk_id, ups_exc)
                        failed_ids.append(sub.chunk_id)
                else:
                    failed_ids.append(sub.chunk_id)

            if processed_ids:
                self._pipeline.update_chunk_status(processed_ids, "PROCESSED")
            if failed_ids:
                self._pipeline.update_chunk_status(failed_ids, "FAILED")

        result.latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        log.info(
            "GraphEnrichmentService completed: candidate=%d, processed=%d, stale=%d, extracted=%d, e_added=%d, r_added=%d, discarded=%d, latency=%.2f ms",
            result.candidate_chunks,
            result.already_processed,
            result.stale_reprocessed,
            result.extracted_chunks,
            result.entities_added,
            result.relationships_added,
            result.discarded_low_confidence,
            result.latency_ms,
        )

        if trace is not None:
            trace.append(self._format_trace(result))

        return result

    def _format_trace(self, res: EnrichmentResult) -> str:
        return (
            f"Graph Enrichment\n"
            f"Candidate Chunks: {res.candidate_chunks}\n"
            f"Already Processed: {res.already_processed}\n"
            f"STALE: {res.stale_reprocessed}\n"
            f"Extracted: {res.extracted_chunks}\n"
            f"Entities Added: {res.entities_added}\n"
            f"Relationships Added: {res.relationships_added}\n"
            f"Discarded: {res.discarded_low_confidence}\n"
            f"Graph Version: {res.graph_version}\n"
            f"Latency: {res.latency_ms} ms"
        )
