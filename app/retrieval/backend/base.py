"""
app.retrieval.backend.base
==========================
Abstract base interface for vector store backends.
Enables clean separation between retrieval orchestration and storage engine,
making future migrations from Neo4j to dedicated vector databases (Milvus, Qdrant, Pinecone)
straightforward.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any


class VectorStoreBackend(ABC):
    """Abstract interface for enterprise vector store providers."""

    @abstractmethod
    def setup_index(self, index_name: str, dimension: int, label: str = "DocumentChunk", property_name: str = "embedding") -> None:
        """Create or verify idempotent vector index definition."""
        pass

    @abstractmethod
    def insert_vectors(self, index_name: str, items: List[Dict[str, Any]]) -> None:
        """Insert or update items with embeddings and metadata.
        
        Args:
            index_name: Target vector index.
            items: List of dictionaries containing at least 'id', 'embedding', and metadata.
        """
        pass

    @abstractmethod
    def search_vectors(
        self,
        index_name: str,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search.
        
        Returns:
            List of dictionaries representing matched objects along with their 'score'.
        """
        pass
