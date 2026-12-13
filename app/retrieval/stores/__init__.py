"""
app.retrieval.stores
====================
Pluggable VectorStore abstraction for Enterprise GraphRAG.
Provides interchangeable storage implementations (Neo4j, InMemory, future Qdrant).
"""

from app.retrieval.stores.base import VectorStore
from app.retrieval.stores.neo4j_store import Neo4jVectorStore
from app.retrieval.stores.in_memory_store import InMemoryVectorStore
from app.retrieval.stores.factory import VectorStoreFactory

__all__ = [
    "VectorStore",
    "Neo4jVectorStore",
    "InMemoryVectorStore",
    "VectorStoreFactory",
]
