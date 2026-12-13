"""
app.embeddings.embedding_factory
================================
Configurable Embedding Factory supporting dynamic model switching between
primary text embedding models (BGE-M3 / MiniLM) and visual models (Jina CLIP v2).

Decouples embedding model instantiation from business logic.
"""

from __future__ import annotations

import os
import threading
from typing import Dict, List, Optional, Any
from sentence_transformers import SentenceTransformer

from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class BaseEmbedderWrapper:
    """Abstract interface for embedder instances vended by the factory."""
    dim: int

    def embed_text(self, text: str) -> List[float]:
        raise NotImplementedError

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        raise NotImplementedError


class SentenceTransformerWrapper(BaseEmbedderWrapper):
    """Wrapper for SentenceTransformer models (e.g. BGE-M3, MiniLM)."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        log.info("Loading SentenceTransformer model: %s", model_name)
        try:
            self.model = SentenceTransformer(model_name, trust_remote_code=True)
            self.dim = self.model.get_sentence_embedding_dimension() or _cfg.text_embedding_dim
            log.info("Loaded %s successfully (dim=%d)", model_name, self.dim)
        except Exception as e:
            log.warning("Failed to load %s (%s). Falling back to mock/default embedder.", model_name, e)
            self.model = None
            self.dim = 384 if "minilm" in model_name.lower() else _cfg.text_embedding_dim

    def embed_text(self, text: str) -> List[float]:
        if not text or not text.strip():
            return [0.0] * self.dim
        if self.model is None:
            # Deterministic mock pseudo-embedding for fallback/offline testing
            val = float(abs(hash(text)) % 1000) / 1000.0
            vec = [val] * self.dim
            return vec
        vec = self.model.encode(text, normalize_embeddings=True)
        return vec.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        sanitized = [t if t and t.strip() else " " for t in texts]
        if self.model is None:
            return [self.embed_text(t) for t in sanitized]
        vecs = self.model.encode(
            sanitized,
            normalize_embeddings=True,
            batch_size=32,
            show_progress_bar=False,
        )
        return [v.tolist() for v in vecs]


class VisualEmbedderWrapper(BaseEmbedderWrapper):
    """Wrapper for multimodal CLIP models (e.g. Jina CLIP v2)."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        log.info("Loading Visual Embedder model: %s", model_name)
        try:
            self.model = SentenceTransformer(model_name, trust_remote_code=True)
            self.dim = self.model.get_sentence_embedding_dimension() or _cfg.visual_embedding_dim
            log.info("Loaded visual model %s successfully (dim=%d)", model_name, self.dim)
        except Exception as e:
            log.warning("Visual model %s offline or unavailable (%s). Using fallback visual embedder.", model_name, e)
            self.model = None
            self.dim = _cfg.visual_embedding_dim

    def embed_text(self, text: str) -> List[float]:
        if not text or not text.strip():
            return [0.0] * self.dim
        if self.model is None:
            val = float(abs(hash("vis:" + text)) % 1000) / 1000.0
            return [val] * self.dim
        vec = self.model.encode(text, normalize_embeddings=True)
        return vec.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        sanitized = [t if t and t.strip() else " " for t in texts]
        if self.model is None:
            return [self.embed_text(t) for t in sanitized]
        vecs = self.model.encode(sanitized, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        return [v.tolist() for v in vecs]


class EmbeddingFactory:
    """Singleton factory managing configurable embedding models."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls) -> EmbeddingFactory:
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._models: Dict[str, BaseEmbedderWrapper] = {}
                cls._instance.default_text_model = _cfg.text_embedding_model
                cls._instance.default_visual_model = _cfg.visual_embedding_model
        return cls._instance

    def get_text_embedder(self, model_name: Optional[str] = None) -> BaseEmbedderWrapper:
        """Get or initialize the configured text embedding model."""
        target_model = model_name or self.default_text_model
        with self._lock:
            if target_model not in self._models:
                self._models[target_model] = SentenceTransformerWrapper(target_model)
            return self._models[target_model]

    def get_visual_embedder(self, model_name: Optional[str] = None) -> BaseEmbedderWrapper:
        """Get or initialize the configured visual embedding model."""
        target_model = model_name or self.default_visual_model
        with self._lock:
            if target_model not in self._models:
                self._models[target_model] = VisualEmbedderWrapper(target_model)
            return self._models[target_model]

    def set_default_text_model(self, model_name: str) -> None:
        """Dynamically switch the primary text model without changing business logic."""
        log.info("Switching default text embedding model to: %s", model_name)
        self.default_text_model = model_name


# Global singleton access
embedding_factory = EmbeddingFactory()
