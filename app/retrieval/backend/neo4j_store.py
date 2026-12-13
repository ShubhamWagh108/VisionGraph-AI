"""
app.retrieval.backend.neo4j_store
=================================
Neo4j implementation of the abstract VectorStoreBackend.
Manages vector similarity indices across multimodal object nodes in Neo4j,
with robust in-memory fallback for offline or local development environments.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Any

from app.retrieval.backend.base import VectorStoreBackend
from app.utils.logger import get_logger

log = get_logger(__name__)


def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Compute cosine similarity between two vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return dot / (norm1 * norm2)


class Neo4jVectorStore(VectorStoreBackend):
    """Neo4j graph database backend for vector similarity indexing and search."""

    def __init__(self, driver: Any = None) -> None:
        self.driver = driver
        self._in_memory_store: Dict[str, List[Dict[str, Any]]] = {}

    def setup_index(self, index_name: str, dimension: int, label: str = "DocumentChunk", property_name: str = "embedding") -> None:
        """Create or verify idempotent Neo4j vector index definition."""
        self._in_memory_store.setdefault(index_name, [])
        if self.driver is None:
            log.debug("Neo4j driver offline/unbound. In-memory index setup initialized for '%s'.", index_name)
            return

        query = f"""
        CREATE VECTOR INDEX {index_name} IF NOT EXISTS
        FOR (n:{label}) ON (n.{property_name})
        OPTIONS {{indexConfig: {{
            `vector.dimensions`: {dimension},
            `vector.similarity_function`: 'cosine'
        }}}}
        """
        try:
            with self.driver.session() as session:
                session.run(query)
            log.info("Verified Neo4j vector index '%s' (dim=%d, label=%s)", index_name, dimension, label)
        except Exception as e:
            log.warning("Could not execute Neo4j index creation for '%s' (%s). Fallback to in-memory store.", index_name, e)

    def insert_vectors(self, index_name: str, items: List[Dict[str, Any]]) -> None:
        """Insert or update items into vector index."""
        store = self._in_memory_store.setdefault(index_name, [])
        for item in items:
            # Update in-memory fallback store
            store = [x for x in store if x.get("id") != item.get("id")]
            store.append(item)
        self._in_memory_store[index_name] = store

        if self.driver is None:
            return

        # Execute MERGE in Neo4j if driver available
        try:
            with self.driver.session() as session:
                for item in items:
                    label = item.get("label", "DocumentChunk")
                    prop = item.get("property_name", "embedding")
                    node_id = item.get("id")
                    vec = item.get("embedding")
                    meta = {k: v for k, v in item.items() if k not in ("id", "embedding", "label", "property_name")}
                    
                    query = f"""
                    MERGE (n:{label} {{chunk_id: $id}})
                    SET n.{prop} = $vec
                    SET n += $meta
                    """
                    session.run(query, id=node_id, vec=vec, meta=meta)
        except Exception as e:
            log.warning("Neo4j vector insertion failed for index '%s' (%s). Items retained in fallback store.", index_name, e)

    def search_vectors(
        self,
        index_name: str,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search."""
        if self.driver is not None:
            try:
                with self.driver.session() as session:
                    res = session.run(
                        """
                        CALL db.index.vector.queryNodes($index_name, $top_k, $query_vector)
                        YIELD node, score
                        RETURN node.chunk_id AS id,
                               node.content AS content,
                               node.modality AS modality,
                               node.source_name AS source_name,
                               node.visual_uri AS visual_uri,
                               node.page_number AS page_number,
                               node.section_name AS section_name,
                               score AS score
                        ORDER BY score DESC
                        """,
                        index_name=index_name,
                        top_k=top_k,
                        query_vector=query_vector,
                    )
                    rows = [dict(r) for r in res]
                    if rows:
                        return rows
            except Exception as e:
                log.debug("Neo4j vector query failed on '%s' (%s). Using fallback store.", index_name, e)

        # Fallback in-memory search
        store = self._in_memory_store.get(index_name, [])
        scored = []
        for item in store:
            vec = item.get("embedding")
            if vec and len(vec) == len(query_vector):
                sim = cosine_similarity(query_vector, vec)
                res_item = dict(item)
                res_item["score"] = sim
                scored.append(res_item)
        scored.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        return scored[:top_k]
