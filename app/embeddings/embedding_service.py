"""
app.embeddings.embedding_service
=================================
Streamlit-cached singleton that vends a shared :class:`Embedder` instance.

Separating the cache concern from the embedding logic means:
  - ``embedder.py`` can be imported in scripts/tests without pulling in Streamlit.
  - The Streamlit app and services always share one loaded model per process.

Usage (inside Streamlit):
    from app.embeddings.embedding_service import get_embedder
    emb = get_embedder()
    vec = emb.embed_text("GraphRAG was developed by Microsoft Research")

Usage (outside Streamlit — scripts, tests):
    from app.embeddings.embedder import Embedder
    emb = Embedder()
"""

from __future__ import annotations

import streamlit as st

from app.embeddings.embedder import Embedder
from app.utils.config import get_config

_cfg = get_config()


@st.cache_resource(
    show_spinner=f"Loading embedding model ({_cfg.embedding_model})…"
)
def get_embedder() -> Embedder:
    """Return a process-wide cached :class:`Embedder`.

    :func:`st.cache_resource` ensures the heavy SentenceTransformer load
    happens exactly once per Streamlit worker process, regardless of how
    many times this function is called across reruns.

    Returns:
        Shared :class:`Embedder` instance.
    """
    return Embedder(_cfg.embedding_model)
