"""
app.ingestion.chunk_indexer
===========================
Manages indexing, querying, and updating status of DocumentChunk nodes
in the Neo4j Chunk Vector Index.
"""

from typing import List, Dict, Any, Optional
from app.models.document_chunk import DocumentChunk
from app.graph.neo4j_manager import Neo4jManager
from app.utils.logger import get_logger

log = get_logger(__name__)


class ChunkIndexer:
    """Handles Neo4j operations for DocumentChunks."""

    def __init__(self, neo4j_manager: Neo4jManager):
        self._mgr = neo4j_manager

    def index_chunks(self, chunks: List[DocumentChunk], job_id: Optional[str] = None) -> int:
        """Batch upsert DocumentChunk nodes into Neo4j with their embeddings."""
        if not chunks:
            return 0

        chunk_data = []
        for c in chunks:
            chunk_data.append({
                "chunk_id": c.chunk_id,
                "source_id": c.source_id,
                "source_name": c.source_name,
                "source_type": c.source_type,
                "content": c.content,
                "modality": getattr(c, "modality", "text"),
                "section_name": c.section_name or "",
                "page_number": c.page_number or 0,
                "graph_status": getattr(c, "graph_status", "UNPROCESSED"),
                "timestamp": c.timestamp,
                "job_id": job_id or "",
                "embedding": c.embedding or []
            })

        cypher = """
        UNWIND $chunks AS c
        MERGE (node:DocumentChunk {chunk_id: c.chunk_id})
        SET node.source_id = c.source_id,
            node.source_name = c.source_name,
            node.source_type = c.source_type,
            node.content = c.content,
            node.modality = c.modality,
            node.section_name = c.section_name,
            node.page_number = c.page_number,
            node.graph_status = c.graph_status,
            node.timestamp = c.timestamp,
            node.job_id = c.job_id,
            node.embedding = c.embedding
        """
        try:
            with self._mgr.driver.session() as session:
                session.run(cypher, chunks=chunk_data)
            log.info(f"ChunkIndexer: Successfully indexed {len(chunks)} chunks in Neo4j.")
            return len(chunks)
        except Exception as e:
            log.error(f"ChunkIndexer failed to index chunks: {e}")
            raise

    def get_unprocessed_chunks(self, job_id: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve UNPROCESSED chunks from Neo4j for progressive enrichment."""
        where_clause = "WHERE node.graph_status = 'UNPROCESSED'"
        params: Dict[str, Any] = {"limit": limit}
        if job_id:
            where_clause += " AND node.job_id = $job_id"
            params["job_id"] = job_id

        cypher = f"""
        MATCH (node:DocumentChunk)
        {where_clause}
        RETURN node.chunk_id AS chunk_id,
               node.source_id AS source_id,
               node.source_name AS source_name,
               node.content AS content,
               node.modality AS modality,
               node.section_name AS section_name
        LIMIT $limit
        """
        try:
            with self._mgr.driver.session() as session:
                result = session.run(cypher, **params)
                records = [record.data() for record in result]
            return records
        except Exception as e:
            log.error(f"ChunkIndexer get_unprocessed_chunks failed: {e}")
            return []

    def update_chunk_status(self, chunk_id: str, status: str) -> None:
        """Update the graph_status property of a DocumentChunk."""
        cypher = """
        MATCH (node:DocumentChunk {chunk_id: $chunk_id})
        SET node.graph_status = $status
        """
        try:
            with self._mgr.driver.session() as session:
                session.run(cypher, chunk_id=chunk_id, status=status)
        except Exception as e:
            log.error(f"ChunkIndexer update_chunk_status failed for '{chunk_id}': {e}")
