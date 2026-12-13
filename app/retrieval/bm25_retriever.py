"""
app.retrieval.bm25_retriever
==============================
Lexical BM25 retriever backed by an in-memory ``rank-bm25`` index built
from the Neo4j Entity corpus.

Architecture
------------
The BM25 index is populated by calling :meth:`build_index` with the full
entity list from ``GraphQueries.fetch_all_entities()``.  The index is held
in process memory and is therefore rebuilt:
  - Once at startup (lazy: on the first ``search()`` call if not pre-built).
  - After each document ingestion via ``build_index()``.

This keeps Neo4j as the single source of truth — no separate index file
is required.

Tokenisation
------------
Each entity's index document is the concatenation of
``name  ·  description  ·  source_chunk`` (space-separated), lower-cased,
and split on whitespace.  This mirrors the field weighting used by
``Embedder.entity_text`` for the vector side.

Scoring
-------
Raw BM25 scores are returned by ``rank-bm25`` as non-negative floats with
no fixed upper bound.  We normalise them to [0, 1] by dividing by the
maximum score in the batch (or 1.0 if the max is zero).  This allows
``FusionRetriever`` to combine them with cosine-similarity scores on equal
footing.

Fallback
--------
If the index has not been built (empty corpus), ``search()`` falls back to
the ``KeywordRetriever`` (Neo4j CONTAINS) so the service never returns
empty-handed.  Callers can detect this via ``result.retriever_name == "keyword_fallback"``.
"""

from __future__ import annotations

import time
from typing import List, Optional

from app.graph.graph_queries import GraphQueries
from app.models.retrieval_result import RetrievalResult
from app.retrieval.base_retriever import BaseRetriever
from app.retrieval.keyword_retriever import KeywordRetriever
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()

# Lazy import — rank-bm25 is an optional dependency at import time so that
# unit tests can run without installing it (they mock the index).
try:
    from rank_bm25 import BM25Okapi
    _BM25_AVAILABLE = True
except ImportError:  # pragma: no cover
    _BM25_AVAILABLE = False
    BM25Okapi = None  # type: ignore[misc,assignment]


def _tokenise(text: str) -> List[str]:
    """Lower-case whitespace tokeniser for BM25 index and query."""
    return text.lower().split()


class BM25Retriever(BaseRetriever):
    """Lexical BM25 retriever over the Neo4j entity corpus.

    Args:
        queries: Open :class:`GraphQueries` instance for corpus loading
                 and keyword fallback.
        top_k:   Default maximum results; can be overridden per ``search()``
                 call.  Defaults to ``config.bm25_top_k``.
    """

    def __init__(
        self,
        queries: GraphQueries,
        top_k: Optional[int] = None,
    ) -> None:
        self._queries = queries
        self._default_top_k = top_k if top_k is not None else _cfg.bm25_top_k
        self._keyword_fallback = KeywordRetriever(queries)

        # Index state
        self._corpus: List[dict] = []          # raw entity rows from Neo4j
        self._tokenised_corpus: List[List[str]] = []
        self._bm25: Optional[BM25Okapi] = None  # type: ignore[type-arg]
        self._index_built: bool = False

    # ------------------------------------------------------------------
    # BaseRetriever contract
    # ------------------------------------------------------------------

    @property
    def retriever_name(self) -> str:
        return "bm25"

    def is_available(self) -> bool:
        """Return True if the in-memory BM25 index is populated."""
        return self._index_built and self._bm25 is not None

    # ------------------------------------------------------------------
    # Index management
    # ------------------------------------------------------------------

    def build_index(self, corpus: Optional[List[dict]] = None) -> int:
        """(Re-)build the BM25 index from the given corpus.

        If *corpus* is ``None`` the method fetches all entities directly
        from Neo4j via ``GraphQueries.fetch_all_entities()``.

        Args:
            corpus: Optional pre-fetched list of entity dicts
                    (keys: name, description, source_doc, source_chunk, type).
                    Pass ``None`` to fetch from Neo4j automatically.

        Returns:
            Number of documents indexed.
        """
        if not _BM25_AVAILABLE:
            log.warning(
                "rank-bm25 is not installed — BM25Retriever will use keyword fallback. "
                "Install with: pip install rank-bm25"
            )
            return 0

        t0 = time.perf_counter()
        rows = corpus if corpus is not None else self._queries.fetch_all_entities()

        if not rows:
            log.warning("BM25Retriever.build_index: corpus is empty — index not built")
            self._index_built = False
            return 0

        self._corpus = rows
        self._tokenised_corpus = [
            _tokenise(
                f"{row.get('name', '')} "
                f"{row.get('description', '')} "
                f"{row.get('source_chunk', '')}"
            )
            for row in rows
        ]
        self._bm25 = BM25Okapi(self._tokenised_corpus)
        self._index_built = True
        elapsed = (time.perf_counter() - t0) * 1000
        log.info(
            "BM25 index built: %d documents in %.1f ms", len(rows), elapsed
        )
        return len(rows)

    def _ensure_index(self) -> None:
        """Lazy index build — called on first ``search()`` if index is cold."""
        if not self._index_built:
            log.info("BM25Retriever: cold index — building lazily from Neo4j")
            self.build_index()

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
    ) -> List[RetrievalResult]:
        """Execute BM25 retrieval for *query*.

        If the index is unavailable, falls back to Neo4j keyword search.

        Args:
            query:  Raw user query string.
            top_k:  Max results; defaults to ``config.bm25_top_k``.

        Returns:
            List of :class:`RetrievalResult` sorted by BM25 score desc.
        """
        t0 = time.perf_counter()
        k = top_k if top_k is not None else self._default_top_k

        self._ensure_index()

        # ── Keyword fallback if index could not be built ─────────────────
        if not self.is_available():
            log.info("BM25Retriever: falling back to keyword CONTAINS search")
            raw = self._keyword_fallback.search(query, limit=k)
            elapsed = (time.perf_counter() - t0) * 1000
            return [
                RetrievalResult(
                    entity=r.get("name", ""),
                    description=r.get("description", ""),
                    source_doc=r.get("source", ""),
                    source_chunk=r.get("chunk", ""),
                    entity_type=r.get("type", ""),
                    score=r.get("similarity_score", 0.5),
                    retriever_name="keyword_fallback",
                    latency_ms=elapsed,
                )
                for r in raw
            ]

        # ── BM25 scoring ─────────────────────────────────────────────────
        query_tokens = _tokenise(query)
        raw_scores: List[float] = self._bm25.get_scores(query_tokens).tolist()

        # Build (score, index) pairs and take top-k
        scored = sorted(
            enumerate(raw_scores), key=lambda x: x[1], reverse=True
        )[:k]

        # Normalise to [0, 1]
        max_score = scored[0][1] if scored and scored[0][1] > 0 else 1.0
        elapsed = (time.perf_counter() - t0) * 1000

        results: List[RetrievalResult] = []
        for idx, raw_score in scored:
            if raw_score <= 0:
                break  # BM25 returns 0 for non-matching terms
            row = self._corpus[idx]
            results.append(
                RetrievalResult(
                    entity=row.get("name", ""),
                    description=row.get("description", ""),
                    source_doc=row.get("source_doc", ""),
                    source_chunk=row.get("source_chunk", ""),
                    entity_type=row.get("type", ""),
                    score=raw_score / max_score,
                    retriever_name=self.retriever_name,
                    latency_ms=elapsed,
                )
            )

        log.info(
            "BM25Retriever: %d results for '%s' (top_k=%d, latency=%.1f ms)",
            len(results), query, k, elapsed,
        )
        return results
