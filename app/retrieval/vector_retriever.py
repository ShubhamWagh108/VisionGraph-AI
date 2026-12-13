"""
app.retrieval.vector_retriever
================================
Vector-search retriever backed by the pluggable VectorStore abstraction.

Implements :class:`BaseRetriever` and returns :class:`RetrievalResult`
objects instead of raw dicts. Business logic (fusion, multi-hop expansion)
lives in ``RetrievalService``.

Observability
-------------
Every ``search_by_embedding()`` call emits a structured log entry with result count,
top_k, and wall-clock latency in milliseconds.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.models.retrieval_result import RetrievalResult
from app.retrieval.base_retriever import BaseRetriever
from app.retrieval.stores.base import VectorStore
from app.retrieval.stores.factory import VectorStoreFactory
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class VectorRetriever(BaseRetriever):
    """Retrieves document chunks using cosine similarity on a pluggable VectorStore.

    Args:
        store: An open instance implementing the :class:`VectorStore` interface.
    """

    def __init__(self, store: Optional[Any] = None) -> None:
        if isinstance(store, VectorStore):
            self._store = store
        else:
            # Resolve store through factory without referencing Neo4j or Cypher directly
            driver = getattr(store, "_mgr", None)
            if driver is not None:
                driver = getattr(driver, "driver", None)
            if driver is not None:
                self._store = VectorStoreFactory.get_store(driver=driver)
            else:
                self._store = VectorStoreFactory.get_store()

    # ------------------------------------------------------------------
    # BaseRetriever contract
    # ------------------------------------------------------------------

    @property
    def retriever_name(self) -> str:
        return "vector"

    def is_available(self) -> bool:
        """Return True if the underlying VectorStore is healthy and available."""
        try:
            return self._store is not None and self._store.health_check()
        except Exception as exc:
            log.warning("VectorStore availability check failed: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
    ) -> List[RetrievalResult]:
        """Execute a vector similarity search.

        .. note::
            This overload accepts a raw *query string* for ABC compliance but
            does not embed it — the caller (RetrievalService) is responsible
            for computing the embedding and calling :meth:`search_by_embedding`
            directly. Passing a query string here will return an empty list
            with a warning.

        Args:
            query: Not used for embedding (use search_by_embedding instead).
            top_k: Maximum results; defaults to config.vector_top_k.

        Returns:
            Empty list (use search_by_embedding).
        """
        log.warning(
            "VectorRetriever.search(query) called without embedding — "
            "use search_by_embedding(vector, top_k) instead."
        )
        return []

    def search_by_embedding(
        self,
        query_embedding: List[float],
        top_k: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> List[RetrievalResult]:
        """Execute a vector similarity search using a pre-computed embedding.

        Args:
            query_embedding: Normalised query embedding vector.
            top_k: Maximum results; defaults to config.vector_top_k.
            filters: Optional metadata filtering criteria passed to VectorStore.

        Returns:
            List of :class:`RetrievalResult` with similarity scores.
        """
        t0 = time.perf_counter()
        k = top_k if top_k is not None else _cfg.vector_top_k

        raw: List[Dict[str, Any]] = []
        try:
            raw = self._store.search_by_embedding(query_embedding, top_k=k, filters=filters)
        except Exception as exc:
            log.warning("Primary VectorStore search failed (%s). Attempting fallback store.", exc)
            try:
                fallback_store = VectorStoreFactory.get_store("in_memory")
                raw = fallback_store.search_by_embedding(query_embedding, top_k=k, filters=filters)
            except Exception as fallback_exc:
                log.error("Fallback VectorStore search also failed: %s", fallback_exc)
                raw = []

        elapsed = (time.perf_counter() - t0) * 1000

        results: List[RetrievalResult] = []
        for r in raw:
            score = float(r.get("score") if r.get("score") is not None else r.get("similarity_score", 0.0))
            
            results.append(
                RetrievalResult(
                    entity=str(r.get("name") or r.get("chunk_id") or r.get("entity", "")),
                    description=str(r.get("description") or r.get("content", "")),
                    source_doc=str(r.get("source_doc") or r.get("source_name") or r.get("source", "")),
                    source_chunk=str(r.get("source_chunk") or r.get("chunk") or r.get("content", "")),
                    entity_type=str(r.get("entity_type") or r.get("type") or r.get("modality", "")),
                    score=score,
                    retriever_name=self.retriever_name,
                    latency_ms=elapsed,
                )
            )

        log.info(
            "VectorRetriever: %d results (top_k=%d, latency=%.1f ms)",
            len(results), k, elapsed,
        )
        return results
