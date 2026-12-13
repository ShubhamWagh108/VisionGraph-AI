"""
app.retrieval.stores.base
=========================
Abstract base interface for Enterprise GraphRAG Vector Stores.
Follows SOLID Open/Closed principle allowing interchangeable storage backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class VectorStore(ABC):
    """Abstract base class for vector store backends."""

    @abstractmethod
    def setup_index(self) -> bool:
        """Create or verify idempotent vector index definition for document chunks.

        Returns:
            bool: True if index creation/verification succeeded, False otherwise.
        """
        pass

    @abstractmethod
    def insert_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Insert or update document chunks with vector embeddings and metadata.

        Args:
            chunks: List of dictionary representations containing 'chunk_id',
                    'embedding', and associated metadata.

        Returns:
            int: Number of chunks successfully inserted or updated.
        """
        pass

    @abstractmethod
    def delete_chunks(self, chunk_ids: List[str]) -> int:
        """Delete document chunks by their unique IDs.

        Args:
            chunk_ids: List of chunk identifiers to delete.

        Returns:
            int: Number of chunks deleted.
        """
        pass

    @abstractmethod
    def search_by_embedding(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search against stored document chunk embeddings.

        Args:
            query_embedding: Normalised query embedding vector.
            top_k: Maximum number of results to return.
            filters: Optional dictionary of metadata filter constraints.

        Returns:
            List[Dict[str, Any]]: Matched chunk records with similarity scores.
        """
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """Check the operational health and reachability of the vector store backend.

        Returns:
            bool: True if the store is healthy and ready, False otherwise.
        """
        pass
