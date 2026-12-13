"""
app.retrieval.fusion_retriever
================================
Reciprocal Rank Fusion (RRF) implementation for merging results from
VectorRetriever, BM25Retriever, and GraphRetriever.

RRF Formula
-----------
Given a set of ranked lists R₁, R₂, … Rₙ (one per retriever), the fused
score for document d is:

    RRF(d) = Σᵢ  1 / (k + rank_i(d))

where:
  - ``rank_i(d)`` is the 1-based position of d in list Rᵢ (or ∞ if absent)
  - ``k`` is a smoothing constant (default 60, from the original 2009 paper)

Absent documents get no contribution from the missing list (their term is
simply omitted from the sum), which naturally ranks documents appearing in
multiple lists higher.

Score normalisation
-------------------
Raw RRF scores are normalised to [0, 1] by dividing by the maximum RRF
score in the fused set.  This produces a ``confidence_score`` suitable for
direct display as a relevance percentage.

Deduplication
-------------
Results are keyed by the lower-cased entity name.  When the same entity
appears in multiple retriever lists, its metadata (description, source_doc,
source_chunk, entity_path, …) is taken from the highest-scoring individual
contribution.

Provenance preservation
-----------------------
Each ``FusionResult`` carries:
  - ``retrieval_sources``  — names of retrievers that contributed this entity
  - ``original_scores``    — per-retriever raw score before fusion
  - ``rrf_score``          — raw un-normalised RRF value (useful for debugging)
  - ``confidence_score``   — normalised final score in [0, 1]

LangGraph extension point
-------------------------
``FusionRetriever`` is stateless after construction and is therefore safe to
use as a LangGraph node.  To expose it as a planner tool::

    # LANGGRAPH_HOOK:
    # @tool
    # def fuse_results_tool(
    #     vector_results: List[dict],
    #     bm25_results: List[dict],
    #     graph_results: List[dict],
    # ) -> List[dict]:
    #     vr = [RetrievalResult(**r) for r in vector_results]
    #     br = [RetrievalResult(**r) for r in bm25_results]
    #     gr = [GraphResult(**r) for r in graph_results]
    #     return [dataclasses.asdict(r) for r in fusion_retriever.fuse(vr, br, gr)]
"""

from __future__ import annotations

import hashlib
import time
from typing import Dict, List, Optional, Union

from app.models.retrieval_result import FusionResult, GraphResult, RetrievalResult
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()

# Type alias for any retriever result
AnyResult = Union[RetrievalResult, GraphResult]


def _chunk_key(result: AnyResult) -> str:
    """Build a stable unique key for a chunk based on content, not entity name.

    Uses (source_doc + source_chunk) content hash so that multiple chunks from
    the same document — even those sharing an entity name — are treated as
    separate entries by FusionRetriever, preserving all passage text.
    """
    payload = f"{result.source_doc}::{result.source_chunk}"
    return hashlib.md5(payload.encode("utf-8"), usedforsecurity=False).hexdigest()


class FusionRetriever:
    """Merges multiple retriever result lists using Reciprocal Rank Fusion.

    Args:
        rrf_k: RRF smoothing constant.  Higher values reduce the impact of
               rank differences.  Default: ``config.rrf_k`` (60).
    """

    def __init__(self, rrf_k: Optional[int] = None) -> None:
        self._rrf_k = rrf_k if rrf_k is not None else _cfg.rrf_k

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fuse(
        self,
        vector_results: List[RetrievalResult],
        bm25_results: List[RetrievalResult],
        graph_results: List[GraphResult],
    ) -> List[FusionResult]:
        """Apply RRF to merge results from all three retrievers.

        Args:
            vector_results: Ranked results from VectorRetriever.
            bm25_results:   Ranked results from BM25Retriever.
            graph_results:  Ranked results from GraphRetriever.

        Returns:
            Deduplicated, RRF-ranked list of :class:`FusionResult`, best first.
        """
        t0 = time.perf_counter()

        # ── Step 1: Collect all unique CHUNKS (not entities) ──────────────
        # Key: stable hash of (source_doc, source_chunk) content
        # This preserves every distinct passage, even when multiple chunks
        # share the same extracted entity name (e.g., "PROFESSIONAL EXPERIENCE").
        chunk_registry: Dict[str, Dict] = {}

        retriever_lists: List[List[AnyResult]] = [
            vector_results,
            bm25_results,
            graph_results,
        ]

        for result_list in retriever_lists:
            for result in result_list:
                key = _chunk_key(result)
                if key not in chunk_registry:
                    chunk_registry[key] = self._init_entity_entry(result)
                else:
                    # If the same chunk appears in multiple retrievers,
                    # keep the highest-scoring metadata but accumulate sources.
                    existing_score = max(
                        chunk_registry[key]["original_scores"].values() or [0]
                    )
                    if result.score > existing_score:
                        self._update_entity_metadata(chunk_registry[key], result)

        # ── Step 2: Compute RRF scores per retriever list ─────────────────
        rrf_scores: Dict[str, float] = {key: 0.0 for key in chunk_registry}

        for result_list in retriever_lists:
            if not result_list:
                continue
            retriever_name = result_list[0].retriever_name

            for rank_0based, result in enumerate(result_list):
                key = _chunk_key(result)
                rank_1based = rank_0based + 1
                rrf_contribution = 1.0 / (self._rrf_k + rank_1based)
                rrf_scores[key] = rrf_scores.get(key, 0.0) + rrf_contribution

                # Record per-retriever original score
                if key in chunk_registry:
                    chunk_registry[key]["original_scores"][retriever_name] = (
                        result.score
                    )
                    if retriever_name not in chunk_registry[key]["retrieval_sources"]:
                        chunk_registry[key]["retrieval_sources"].append(retriever_name)

        # Use chunk_registry as entity_registry going forward
        entity_registry = chunk_registry

        # ── Step 3: Normalise scores ──────────────────────────────────────
        max_rrf = max(rrf_scores.values()) if rrf_scores else 1.0
        if max_rrf == 0.0:
            max_rrf = 1.0

        # ── Step 4: Sort and build FusionResult list ──────────────────────
        sorted_keys = sorted(rrf_scores.keys(), key=lambda k: rrf_scores[k], reverse=True)

        fusion_results: List[FusionResult] = []
        for final_rank, key in enumerate(sorted_keys, start=1):
            entry = entity_registry[key]
            raw_rrf = rrf_scores[key]
            confidence = raw_rrf / max_rrf

            fusion_results.append(
                FusionResult(
                    entity=entry["entity"],
                    description=entry["description"],
                    source_doc=entry["source_doc"],
                    source_chunk=entry["source_chunk"],
                    entity_type=entry["entity_type"],
                    final_rank=final_rank,
                    confidence_score=confidence,
                    retrieval_sources=entry["retrieval_sources"],
                    original_scores=entry["original_scores"],
                    rrf_score=raw_rrf,
                    entity_path=entry.get("entity_path", []),
                    relationship_path=entry.get("relationship_path", []),
                    graph_score=entry.get("graph_score", 0.0),
                )
            )

        elapsed = (time.perf_counter() - t0) * 1000
        self._log_fusion_stats(fusion_results, elapsed)
        return fusion_results

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _init_entity_entry(result: AnyResult) -> Dict:
        """Initialise a registry entry from the first occurrence of an entity."""
        entry: Dict = {
            "entity": result.entity,
            "description": result.description,
            "source_doc": result.source_doc,
            "source_chunk": result.source_chunk,
            "entity_type": result.entity_type,
            "original_scores": {result.retriever_name: result.score},
            "retrieval_sources": [result.retriever_name],
            "entity_path": [],
            "relationship_path": [],
            "graph_score": 0.0,
        }
        # Capture graph-specific fields if present
        if isinstance(result, GraphResult):
            entry["entity_path"] = result.entity_path
            entry["relationship_path"] = result.relationship_path
            entry["graph_score"] = result.graph_score
        return entry

    @staticmethod
    def _update_entity_metadata(entry: Dict, result: AnyResult) -> None:
        """Overwrite metadata fields with a higher-scoring result's data."""
        entry["description"] = result.description or entry["description"]
        entry["source_doc"] = result.source_doc or entry["source_doc"]
        entry["source_chunk"] = result.source_chunk or entry["source_chunk"]
        entry["entity_type"] = result.entity_type or entry["entity_type"]
        if isinstance(result, GraphResult):
            entry["entity_path"] = result.entity_path
            entry["relationship_path"] = result.relationship_path
            entry["graph_score"] = result.graph_score

    @staticmethod
    def _log_fusion_stats(results: List[FusionResult], elapsed_ms: float) -> None:
        """Emit structured observability log for the fusion step."""
        if not results:
            log.info("FusionRetriever: no results to fuse (%.1f ms)", elapsed_ms)
            return

        multi_source = sum(1 for r in results if len(r.retrieval_sources) > 1)
        score_values = [r.confidence_score for r in results]
        avg_score = sum(score_values) / len(score_values)

        log.info(
            "FusionRetriever: %d fused results | multi-source=%d | "
            "avg_confidence=%.3f | top_confidence=%.3f | latency=%.1f ms",
            len(results),
            multi_source,
            avg_score,
            score_values[0] if score_values else 0.0,
            elapsed_ms,
        )

        # Score distribution snapshot (top 5)
        for r in results[:5]:
            log.debug(
                "  rank=%d entity='%s' rrf=%.4f confidence=%.3f sources=%s scores=%s",
                r.final_rank,
                r.entity,
                r.rrf_score,
                r.confidence_score,
                r.retrieval_sources,
                r.original_scores,
            )
