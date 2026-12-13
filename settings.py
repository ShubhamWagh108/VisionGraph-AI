"""Root settings module re-exporting from app.settings."""

from app.settings import VECTOR_STORE, CHUNK_VECTOR_INDEX_NAME, VECTOR_DIMENSION

__all__ = ["VECTOR_STORE", "CHUNK_VECTOR_INDEX_NAME", "VECTOR_DIMENSION"]
