"""
app.retrieval.stores.factory
============================
Factory responsible for instantiating pluggable VectorStore backends.
Enables configuration-driven switching between Neo4j, InMemory, and future Qdrant.
"""

from __future__ import annotations

from typing import Any, Optional

from app.retrieval.stores.base import VectorStore
from app.retrieval.stores.in_memory_store import InMemoryVectorStore
from app.retrieval.stores.neo4j_store import Neo4jVectorStore
from app.settings import VECTOR_STORE
from app.utils.logger import get_logger

log = get_logger(__name__)


class VectorStoreFactory:
    """Factory producing concrete VectorStore implementations."""

    @staticmethod
    def get_store(store_type: Optional[str] = None, **kwargs: Any) -> VectorStore:
        """Instantiate a concrete VectorStore based on configuration or override.

        Args:
            store_type: Optional override ('neo4j', 'in_memory', 'qdrant').
                        Defaults to settings.VECTOR_STORE if not provided.
            **kwargs: Optional dependency injection parameters passed to the store
                      constructor (e.g., driver, uri, index_name).

        Returns:
            VectorStore: A concrete implementation of the VectorStore interface.
        """
        backend = (store_type or VECTOR_STORE).lower().strip()

        if backend == "neo4j":
            log.info("VectorStoreFactory: instantiating Neo4jVectorStore.")
            return Neo4jVectorStore(**kwargs)
        elif backend in ("in_memory", "inmemory", "memory"):
            log.info("VectorStoreFactory: instantiating InMemoryVectorStore.")
            return InMemoryVectorStore()
        elif backend == "qdrant":
            raise NotImplementedError("QdrantVectorStore is scheduled for a future architectural phase.")
        else:
            log.warning("Unknown VECTOR_STORE backend '%s'. Falling back to InMemoryVectorStore.", backend)
            return InMemoryVectorStore()
