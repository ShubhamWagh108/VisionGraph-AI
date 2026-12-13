"""
app.embeddings.embedder
=======================
Core SentenceTransformer wrapper for producing 384-dim cosine-normalised
embeddings from entity text (name + description concatenation).

This module is framework-agnostic — it does NOT import streamlit.
The Streamlit-cached singleton lives in embedding_service.py.
"""

from __future__ import annotations

from typing import List

from sentence_transformers import SentenceTransformer

from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)

_cfg = get_config()

#: Default embedding model name resolved from config
DEFAULT_MODEL = _cfg.embedding_model
#: Expected output dimensionality
EMBEDDING_DIM = _cfg.embedding_dim


class Embedder:
    """Thin wrapper around :class:`SentenceTransformer` for KG-RAG use.

    Attributes:
        model: The underlying SentenceTransformer instance.
        dim:   Expected dimensionality of output vectors.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        log.info("Loading embedding model via factory: %s", model_name)
        from app.embeddings.embedding_factory import embedding_factory
        self._backend = embedding_factory.get_text_embedder(model_name)
        self.model = getattr(self._backend, "model", None)
        self.dim = self._backend.dim
        log.info("Embedding model ready (dim=%d)", self.dim)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def embed_text(self, text: str) -> List[float]:
        """Embed a single string into a cosine-normalised float vector."""
        return self._backend.embed_text(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Batch-encode multiple strings efficiently."""
        return self._backend.embed_batch(texts)

    @staticmethod
    def entity_text(name: str, description: str) -> str:
        """Build the canonical embedding text for an entity.

        Concatenates *name* and *description* (in that order) so the vector
        captures both the entity's identity and its semantic meaning.
        Empty / whitespace parts are excluded.

        Args:
            name:        Entity surface form.
            description: Entity description derived from source text.

        Returns:
            Single string used as input to the encoder.
        """
        parts = [p for p in (name, description) if p and p.strip()]
        return " ".join(parts)
