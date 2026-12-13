"""
app.retrieval.stores.in_memory_store
====================================
Thread-safe InMemory implementation of the VectorStore abstraction.
Uses custom Read/Write locks allowing high-concurrency read operations
and exclusive write operations. Serves as reliable offline fallback.
"""

from __future__ import annotations

import math
import threading
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from app.retrieval.stores.base import VectorStore
from app.utils.logger import get_logger

log = get_logger(__name__)


class ReadWriteLock:
    """Thread-safe synchronization primitive allowing multiple readers or one writer."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._readers: int = 0
        self._writer: bool = False

    def acquire_read(self) -> None:
        with self._cond:
            while self._writer:
                self._cond.wait()
            self._readers += 1

    def release_read(self) -> None:
        with self._cond:
            self._readers -= 1
            if self._readers == 0:
                self._cond.notify_all()

    def acquire_write(self) -> None:
        with self._cond:
            while self._writer or self._readers > 0:
                self._cond.wait()
            self._writer = True

    def release_write(self) -> None:
        with self._cond:
            self._writer = False
            self._cond.notify_all()

    @contextmanager
    def read_lock(self) -> Iterator[None]:
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()

    @contextmanager
    def write_lock(self) -> Iterator[None]:
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()


def _cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Compute cosine similarity between two numeric vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return dot / (norm1 * norm2)


class InMemoryVectorStore(VectorStore):
    """Thread-safe in-memory vector store storing document chunks."""

    def __init__(self) -> None:
        """Initialize empty chunk storage with read/write synchronization."""
        self._store: Dict[str, Dict[str, Any]] = {}
        self._rw_lock = ReadWriteLock()

    def setup_index(self) -> bool:
        """Initialize or clear index structures."""
        with self._rw_lock.write_lock():
            log.info("InMemoryVectorStore index initialized.")
            return True

    def insert_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Insert or update chunks inside the in-memory dictionary under write lock."""
        if not chunks:
            return 0

        inserted = 0
        with self._rw_lock.write_lock():
            for chunk in chunks:
                chunk_id = chunk.get("chunk_id")
                if not chunk_id:
                    continue
                chunk_id_str = str(chunk_id)
                embedding = chunk.get("embedding", [])
                meta = {
                    k: v for k, v in chunk.items()
                    if k not in ("chunk_id", "embedding")
                }
                self._store[chunk_id_str] = {
                    "chunk_id": chunk_id_str,
                    "embedding": embedding,
                    "metadata": meta,
                }
                inserted += 1

        log.debug("InMemoryVectorStore: inserted/updated %d chunks.", inserted)
        return inserted

    def delete_chunks(self, chunk_ids: List[str]) -> int:
        """Delete specified chunk IDs from storage under write lock."""
        if not chunk_ids:
            return 0

        deleted = 0
        with self._rw_lock.write_lock():
            for cid in chunk_ids:
                cid_str = str(cid)
                if cid_str in self._store:
                    del self._store[cid_str]
                    deleted += 1

        log.debug("InMemoryVectorStore: deleted %d chunks.", deleted)
        return deleted

    def search_by_embedding(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search top-k most similar chunks using cosine similarity under read lock."""
        if not query_embedding:
            return []

        scored_candidates: List[Dict[str, Any]] = []

        with self._rw_lock.read_lock():
            for entry in self._store.values():
                meta = entry.get("metadata", {})
                
                # Check metadata filters if specified
                if filters:
                    match = True
                    for k, v in filters.items():
                        # Match against metadata or top-level entry keys
                        if meta.get(k) != v and entry.get(k) != v:
                            match = False
                            break
                    if not match:
                        continue

                vec = entry.get("embedding", [])
                sim = _cosine_similarity(query_embedding, vec) if vec else 0.0

                result_record = {
                    "chunk_id": entry["chunk_id"],
                    "score": sim,
                }
                result_record.update(meta)
                scored_candidates.append(result_record)

        # Sort descending by similarity score
        scored_candidates.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        return scored_candidates[:top_k]

    def health_check(self) -> bool:
        """Verify memory storage health."""
        with self._rw_lock.read_lock():
            return isinstance(self._store, dict)
