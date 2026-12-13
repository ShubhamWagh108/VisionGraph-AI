"""app.embeddings — public re-exports."""

from app.embeddings.embedder import Embedder, EMBEDDING_DIM
from app.embeddings.embedding_service import get_embedder

__all__ = ["Embedder", "EMBEDDING_DIM", "get_embedder"]
