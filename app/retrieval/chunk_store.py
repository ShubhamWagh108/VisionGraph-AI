"""
app.retrieval.chunk_store
==========================
In-memory chunk store that serves as a fallback retrieval backend when
Neo4j is offline.  Chunks are stored after embedding and can be searched
using cosine similarity against the query embedding.

This allows the full Q&A pipeline to work even without a running Neo4j
database, using only the Python process memory.
"""

from __future__ import annotations

import math
import threading
from typing import List, Dict, Any, Optional


class InMemoryChunkStore:
    """Singleton in-memory store for embedded document chunks.

    Chunks are inserted during ingestion via ``add_chunks()`` and searched
    via ``search_by_embedding()`` using cosine similarity.
    """

    _instance: Optional[InMemoryChunkStore] = None
    _lock = threading.Lock()

    def __new__(cls) -> InMemoryChunkStore:
        with cls._lock:
            if cls._instance is None:
                inst = super().__new__(cls)
                inst._chunks: List[Dict[str, Any]] = []
                cls._instance = inst
        return cls._instance

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def add_chunks(self, chunks: List[Dict[str, Any]]) -> None:
        """Store a list of chunk dicts.

        Expected keys per chunk:
          - chunk_id (str)
          - content (str)
          - source_name (str)
          - embedding (List[float])
          - section_name (str, optional)
          - page_number (int, optional)
          - modality (str, optional)
          - job_id (str, optional)
        """
        with self._lock:
            existing_ids = {c["chunk_id"] for c in self._chunks}
            for c in chunks:
                if c.get("chunk_id") and c["chunk_id"] not in existing_ids:
                    self._chunks.append(c)
                    existing_ids.add(c["chunk_id"])

    def clear(self) -> None:
        """Remove all stored chunks (use with care)."""
        with self._lock:
            self._chunks.clear()

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._chunks)

    def is_populated(self) -> bool:
        return len(self._chunks) > 0

    def search_by_embedding(
        self,
        query_embedding: List[float],
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """Return top-K chunks ranked by cosine similarity to query_embedding."""
        if not self._chunks or not query_embedding:
            return []

        scored: List[tuple[float, Dict[str, Any]]] = []
        for chunk in self._chunks:
            emb = chunk.get("embedding")
            if not emb or len(emb) != len(query_embedding):
                continue
            score = _cosine_similarity(query_embedding, emb)
            scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]

    def search_by_text(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Simple keyword search across chunk content (BM25 fallback)."""
        if not self._chunks or not query:
            return []

        query_tokens = set(query.lower().split())
        scored: List[tuple[int, Dict[str, Any]]] = []
        for chunk in self._chunks:
            content = chunk.get("content", "").lower()
            hits = sum(1 for t in query_tokens if t in content)
            if hits > 0:
                scored.append((hits, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]

    def all_chunks(self) -> List[Dict[str, Any]]:
        """Return all stored chunks."""
        return list(self._chunks)


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# Module-level singleton
chunk_store = InMemoryChunkStore()
