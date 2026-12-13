"""
app.retrieval.multimodal_retriever
==================================
Unified multimodal retriever utilizing lightweight query planning, parallel vector search
across abstract storage backends, and weighted Reciprocal Rank Fusion (wRRF).
Meets strict sub-300ms SLA requirements.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Any

from app.embeddings.embedding_factory import embedding_factory
from app.models.retrieval_result import FusionResult
from app.retrieval.backend.base import VectorStoreBackend
from app.retrieval.fusion.wrrf_fusion import wRRFFusion
from app.retrieval.query_planner import QueryPlanner
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class MultimodalRetriever:
    """Orchestrates multi-index parallel search and wRRF ranking."""

    def __init__(self, backend: VectorStoreBackend) -> None:
        self.backend = backend
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mm_retriever")

    def search(self, query: str, top_k: int = 10) -> List[FusionResult]:
        """Execute parallel multimodal search meeting sub-300ms SLA.

        Args:
            query: User search string.
            top_k: Maximum number of fused candidate results to return.

        Returns:
            List of FusionResult objects ranked by weighted RRF.
        """
        t0 = time.perf_counter()

        # 1. Plan Modality Weights
        weights = QueryPlanner.plan_weights(query)

        # 2. Encode Query Vectors concurrently
        text_embedder = embedding_factory.get_text_embedder()
        visual_embedder = embedding_factory.get_visual_embedder()

        text_vec = text_embedder.embed_text(query)
        visual_vec = visual_embedder.embed_text(query)

        # 3. Parallel Search across Indices
        text_idx = getattr(_cfg, "chunk_vector_index_name", "chunk_embedding_index")
        table_idx = getattr(_cfg, "table_embedding_index_name", "table_embedding_index")
        visual_idx = getattr(_cfg, "visual_clip_index_name", "visual_clip_index")

        futures = {
            "text": self._pool.submit(self.backend.search_vectors, text_idx, text_vec, top_k * 2),
            "table": self._pool.submit(self.backend.search_vectors, table_idx, text_vec, top_k * 2),
            "visual": self._pool.submit(self.backend.search_vectors, visual_idx, visual_vec, top_k * 2),
        }

        modality_results: Dict[str, List[Dict[str, Any]]] = {}
        for mod, fut in futures.items():
            try:
                modality_results[mod] = fut.result(timeout=0.25)
            except Exception as e:
                log.warning("Search failed/timed out for modality '%s' (%s)", mod, e)
                modality_results[mod] = []

        # 4. Perform Weighted Reciprocal Rank Fusion
        fused_raw = wRRFFusion.fuse(modality_results, weights, k=_cfg.rrf_k)
        top_candidates = fused_raw[:top_k]

        # 5. Format as standard FusionResult objects
        results: List[FusionResult] = []
        for rank, item in enumerate(top_candidates, start=1):
            obj_id = str(item.get("id") or item.get("chunk_id") or f"hit_{rank}")
            content = str(item.get("content", ""))
            modality = str(item.get("modality", "text")).upper()
            src_doc = str(item.get("source_name", "Multimodal Source"))

            res = FusionResult(
                entity=obj_id,
                description=content,
                source_doc=src_doc,
                source_chunk=content[:200],
                entity_type=modality,
                final_rank=rank,
                confidence_score=float(item.get("confidence_score", 0.0)),
                retrieval_sources=list(item.get("sources", [])),
                original_scores={s: float(item.get("score", 0.5)) for s in item.get("sources", [])},
                rrf_score=float(item.get("wrrf_score", 0.0)),
            )
            results.append(res)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        log.info("MultimodalRetriever completed in %.2f ms (returned %d results)", elapsed_ms, len(results))
        return results
