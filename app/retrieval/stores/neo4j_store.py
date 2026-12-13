"""
app.retrieval.stores.neo4j_store
================================
Neo4j implementation of the VectorStore abstraction.
Manages vector similarity search and storage strictly over document chunks
using the canonical chunk_embedding_index.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.retrieval.stores.base import VectorStore
from app.settings import CHUNK_VECTOR_INDEX_NAME, VECTOR_DIMENSION
from app.utils.logger import get_logger

log = get_logger(__name__)


class Neo4jVectorStore(VectorStore):
    """Neo4j vector store implementation querying ONLY DocumentChunk nodes."""

    def __init__(
        self,
        driver: Optional[Any] = None,
        uri: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        index_name: str = CHUNK_VECTOR_INDEX_NAME,
        dimension: int = VECTOR_DIMENSION,
    ) -> None:
        """Initialize Neo4j vector store via Dependency Injection.

        Args:
            driver: Optional pre-configured Neo4j driver instance.
            uri: Connection URI if driver is not provided.
            user: Username for authentication.
            password: Password for authentication.
            index_name: Name of the chunk vector index.
            dimension: Embedding vector dimension.
        """
        self.driver = driver
        self.uri = uri
        self.user = user
        self.password = password
        self.index_name = index_name
        self.dimension = dimension

    def connect(self) -> None:
        """Connect to Neo4j if driver is not already injected or initialized."""
        if self.driver is None:
            if not self.uri:
                from app.utils.config import get_config
                cfg = get_config()
                self.uri = cfg.neo4j_uri
                self.user = self.user or cfg.neo4j_user
                self.password = self.password or cfg.neo4j_password

            try:
                from neo4j import GraphDatabase
                self.driver = GraphDatabase.driver(
                    self.uri, auth=(self.user, self.password)
                )
            except Exception as exc:
                log.error("Failed to initialize Neo4j driver: %s", exc)

    def setup_index(self) -> bool:
        """Create or verify idempotent vector index definition for document chunks."""
        self.connect()
        if self.driver is None:
            log.error("Cannot setup index: Neo4j driver is not connected.")
            return False

        cypher = (
            f"CREATE VECTOR INDEX {self.index_name} IF NOT EXISTS "
            f"FOR (c:DocumentChunk) ON (c.embedding) "
            f"OPTIONS {{ indexConfig: {{ "
            f"`vector.dimensions`: {self.dimension}, "
            f"`vector.similarity_function`: 'cosine' "
            f"}} }}"
        )
        try:
            with self.driver.session() as session:
                session.run(cypher)
            log.info("Neo4j chunk vector index '%s' created/verified (dim=%d)", self.index_name, self.dimension)
            return True
        except Exception as exc:
            log.error("Failed to create Neo4j vector index '%s': %s", self.index_name, exc)
            return False

    def insert_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Insert or update document chunks with embeddings in Neo4j."""
        if not chunks:
            return 0
        self.connect()
        if self.driver is None:
            log.error("Cannot insert chunks: Neo4j driver is not connected.")
            return 0

        inserted = 0
        cypher = """
        MERGE (c:DocumentChunk {chunk_id: $chunk_id})
        SET c.embedding = $embedding
        SET c += $metadata
        """
        try:
            with self.driver.session() as session:
                for chunk in chunks:
                    chunk_id = chunk.get("chunk_id")
                    if not chunk_id:
                        continue
                    embedding = chunk.get("embedding")
                    meta = {
                        k: v for k, v in chunk.items()
                        if k not in ("chunk_id", "embedding") and v is not None
                    }
                    session.run(cypher, chunk_id=str(chunk_id), embedding=embedding, metadata=meta)
                    inserted += 1
            return inserted
        except Exception as exc:
            log.error("Failed to insert chunks into Neo4j: %s", exc)
            return inserted

    def delete_chunks(self, chunk_ids: List[str]) -> int:
        """Delete document chunks by ID from Neo4j."""
        if not chunk_ids:
            return 0
        self.connect()
        if self.driver is None:
            log.error("Cannot delete chunks: Neo4j driver is not connected.")
            return 0

        cypher = """
        MATCH (c:DocumentChunk)
        WHERE c.chunk_id IN $chunk_ids
        DELETE c
        RETURN count(c) AS deleted_count
        """
        try:
            with self.driver.session() as session:
                result = session.run(cypher, chunk_ids=[str(cid) for cid in chunk_ids])
                record = result.single()
                return int(record["deleted_count"]) if record else 0
        except Exception as exc:
            log.error("Failed to delete chunks from Neo4j: %s", exc)
            return 0

    def search_by_embedding(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search querying ONLY chunk_embedding_index."""
        self.connect()
        if self.driver is None or not query_embedding:
            return []

        where_clauses = []
        params: Dict[str, Any] = {
            "index_name": self.index_name,
            "search_k": top_k * 5 if filters else top_k,
            "query_vector": query_embedding,
            "final_k": top_k,
        }

        if filters:
            for i, (k, v) in enumerate(filters.items()):
                param_key = f"filter_{i}"
                where_clauses.append(f"node.{k} = ${param_key}")
                params[param_key] = v

        where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        cypher = f"""
        CALL db.index.vector.queryNodes($index_name, $search_k, $query_vector)
        YIELD node, score
        {where_str}
        RETURN node, score
        ORDER BY score DESC
        LIMIT $final_k
        """

        try:
            results = []
            with self.driver.session() as session:
                res = session.run(cypher, **params)
                for record in res:
                    node_data = dict(record["node"])
                    node_data["score"] = float(record["score"])
                    node_data["chunk_id"] = node_data.get("chunk_id") or str(record["node"].element_id)
                    results.append(node_data)
            return results
        except Exception as exc:
            log.error("Neo4j vector search failed on index '%s': %s", self.index_name, exc)
            return []

    def health_check(self) -> bool:
        """Verify reachability and connectivity of Neo4j database."""
        self.connect()
        if self.driver is None:
            return False
        try:
            self.driver.verify_connectivity()
            return True
        except Exception as exc:
            log.warning("Neo4j health check failed: %s", exc)
            return False
