"""
app.settings
============
Centralised configuration settings for vector storage foundation.
"""

from __future__ import annotations

import os

# Vector Store backend selection: "neo4j" or "in_memory" (future: "qdrant")
VECTOR_STORE: str = os.environ.get("VECTOR_STORE", "neo4j")

# Canonical index name for document chunks
CHUNK_VECTOR_INDEX_NAME: str = os.environ.get("CHUNK_VECTOR_INDEX_NAME", "chunk_embedding_index")

# Dimension of vector embeddings (e.g., all-MiniLM-L6-v2 is 384)
VECTOR_DIMENSION: int = int(os.environ.get("VECTOR_DIMENSION", "384"))
