"""
app.utils.config
================
Centralised configuration loaded from environment variables with sensible defaults.

Usage:
    from app.utils.config import get_config
    cfg = get_config()
    print(cfg.neo4j_uri)

All settings can be overridden via environment variables or an .env file
(loaded by python-dotenv when available).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

# Optional dotenv support — silently ignored if not installed
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass(frozen=True)
class Config:
    """Immutable configuration snapshot.

    Frozen so it can be safely shared across modules without mutation risk.
    """

    # ── Neo4j ──────────────────────────────────────────────────────────────
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str

    # ── Ollama / LLM ───────────────────────────────────────────────────────
    ollama_host: str
    llm_model: str
    vision_model: str

    # ── Enterprise Additions ───────────────────────────────────────────────
    redis_url: str
    jwt_secret_key: str
    enable_langsmith: bool
    enable_audit_logs: bool

    # ── Embeddings ─────────────────────────────────────────────────────────
    embedding_model: str
    embedding_dim: int
    text_embedding_model: str
    text_embedding_dim: int
    visual_embedding_model: str
    visual_embedding_dim: int

    # ── Vector index ───────────────────────────────────────────────────────
    vector_index_name: str
    chunk_vector_index_name: str
    table_embedding_index_name: str
    visual_clip_index_name: str
    vector_top_k: int

    # ── BM25 retriever ─────────────────────────────────────────────────────
    bm25_top_k: int

    # ── Graph retriever ────────────────────────────────────────────────────
    graph_hop_limit: int
    graph_seed_limit: int
    graph_schema_version: int
    graph_confidence_threshold: float

    # ── Reciprocal Rank Fusion ─────────────────────────────────────────────
    rrf_k: int


def get_config() -> Config:
    """Build a Config object from environment variables.

    Environment variables (all optional, defaults shown):
        NEO4J_URI            bolt://localhost:7687
        NEO4J_USER           neo4j
        NEO4J_PASSWORD       password
        OLLAMA_HOST          http://localhost:11434
        LLM_MODEL            llama3.2
        EMBEDDING_MODEL      sentence-transformers/all-MiniLM-L6-v2
        EMBEDDING_DIM        384
        VECTOR_INDEX_NAME    entity_embedding
        VECTOR_TOP_K         10
        BM25_TOP_K           10
        GRAPH_HOP_LIMIT      2
        GRAPH_SEED_LIMIT     3
        GRAPH_SCHEMA_VERSION 1
        GRAPH_CONFIDENCE_THRESHOLD 0.75
        RRF_K                60
    """
    return Config(
        neo4j_uri=os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        neo4j_user=os.environ.get("NEO4J_USER", "neo4j"),
        neo4j_password=os.environ.get("NEO4J_PASSWORD", "password"),
        ollama_host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
        llm_model=os.environ.get("LLM_MODEL", "llama3.2"),
        vision_model=os.environ.get("VISION_MODEL", "llama3.2-vision"),
        redis_url=os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
        jwt_secret_key=os.environ.get("JWT_SECRET_KEY", "super-secret-key-change-in-prod"),
        enable_langsmith=os.environ.get("ENABLE_LANGSMITH", "false").lower() == "true",
        enable_audit_logs=os.environ.get("ENABLE_AUDIT_LOGS", "true").lower() == "true",
        embedding_model=os.environ.get(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ),
        embedding_dim=int(os.environ.get("EMBEDDING_DIM", "384")),
        text_embedding_model=os.environ.get("TEXT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        text_embedding_dim=int(os.environ.get("TEXT_EMBEDDING_DIM", "384")),
        visual_embedding_model=os.environ.get("VISUAL_EMBEDDING_MODEL", "sentence-transformers/clip-ViT-B-32"),
        visual_embedding_dim=int(os.environ.get("VISUAL_EMBEDDING_DIM", "512")),
        vector_index_name=os.environ.get("VECTOR_INDEX_NAME", "entity_embedding"),
        chunk_vector_index_name=os.environ.get("CHUNK_VECTOR_INDEX_NAME", "chunk_embedding_index"),
        table_embedding_index_name=os.environ.get("TABLE_EMBEDDING_INDEX_NAME", "table_embedding_index"),
        visual_clip_index_name=os.environ.get("VISUAL_CLIP_INDEX_NAME", "visual_clip_index"),
        vector_top_k=int(os.environ.get("VECTOR_TOP_K", "10")),
        bm25_top_k=int(os.environ.get("BM25_TOP_K", "10")),
        graph_hop_limit=int(os.environ.get("GRAPH_HOP_LIMIT", "2")),
        graph_seed_limit=int(os.environ.get("GRAPH_SEED_LIMIT", "3")),
        graph_schema_version=int(os.environ.get("GRAPH_SCHEMA_VERSION", "1")),
        graph_confidence_threshold=float(os.environ.get("GRAPH_CONFIDENCE_THRESHOLD", "0.75")),
        rrf_k=int(os.environ.get("RRF_K", "60")),
    )
