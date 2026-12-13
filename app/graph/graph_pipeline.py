"""
app.graph.graph_pipeline
========================
Neo4j persistence pipeline ensuring idempotent MERGE operations for lazy graph construction.
"""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional, Tuple
from app.graph.graph_models import ExtractedSubgraph
from app.graph.neo4j_manager import Neo4jManager
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class GraphPipeline:
    """Manages transactional Neo4j graph construction and status tracking."""

    def __init__(self, neo4j_manager: Optional[Any] = None) -> None:
        if neo4j_manager is not None:
            self._mgr = neo4j_manager
        else:
            try:
                self._mgr = Neo4jManager(_cfg.neo4j_uri, _cfg.neo4j_user, _cfg.neo4j_password)
            except Exception as exc:
                log.warning("GraphPipeline failed to initialize Neo4jManager: %s", exc)
                self._mgr = None

    def get_chunk_statuses(self, chunk_ids: List[str]) -> Dict[str, str]:
        """Fetch the current graph_status property for a list of chunk IDs."""
        if not chunk_ids or not getattr(self._mgr, "driver", None):
            return {}

        cypher = """
        UNWIND $chunk_ids AS cid
        MATCH (c:DocumentChunk {chunk_id: cid})
        RETURN c.chunk_id AS chunk_id, coalesce(c.graph_status, 'UNPROCESSED') AS status
        """
        statuses: Dict[str, str] = {}
        try:
            with self._mgr.driver.session() as session:
                result = session.run(cypher, chunk_ids=chunk_ids)
                for record in result:
                    statuses[record["chunk_id"]] = record["status"]
        except Exception as exc:
            log.warning("GraphPipeline failed to fetch chunk statuses: %s", exc)
        return statuses

    def update_chunk_status(self, chunk_ids: List[str], status: str) -> None:
        """Update the graph_status property for one or more DocumentChunk nodes."""
        if not chunk_ids or not getattr(self._mgr, "driver", None):
            return

        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        cypher = """
        UNWIND $chunk_ids AS cid
        MERGE (c:DocumentChunk {chunk_id: cid})
        SET c.graph_status = $status,
            c.graph_version = $graph_version,
            c.last_processed_at = $now
        """
        try:
            with self._mgr.driver.session() as session:
                session.run(
                    cypher,
                    chunk_ids=chunk_ids,
                    status=status,
                    graph_version=_cfg.graph_schema_version,
                    now=now,
                )
        except Exception as exc:
            log.warning("GraphPipeline failed to update status to '%s' for %d chunks: %s", status, len(chunk_ids), exc)

    def upsert_subgraph(self, subgraph: ExtractedSubgraph) -> Tuple[int, int]:
        """Idempotently MERGE all entities and relationships in an ExtractedSubgraph into Neo4j.

        Returns:
            Tuple of (entities_added, relationships_added).
        """
        if not getattr(self._mgr, "driver", None):
            return len(subgraph.entities), len(subgraph.relationships)

        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        entities_added = 0
        relationships_added = 0

        # Filter entities above confidence threshold
        valid_entities = [
            e for e in subgraph.entities
            if getattr(e, "confidence", 1.0) >= _cfg.graph_confidence_threshold
        ]

        if valid_entities:
            entity_data = []
            for e in valid_entities:
                entity_data.append({
                    "name": e.name,
                    "type": e.entity_type,
                    "description": e.description,
                    "source_doc": getattr(e, "source_doc", "") or subgraph.source_doc,
                    "source_chunk_id": getattr(e, "chunk_id", "") or subgraph.chunk_id,
                    "page_number": getattr(e, "page_number", 1) or subgraph.page_number,
                    "confidence": getattr(e, "confidence", 1.0),
                    "graph_version": getattr(e, "graph_version", _cfg.graph_schema_version),
                    "created_at": getattr(e, "created_at", "") or now,
                    "updated_at": getattr(e, "updated_at", "") or now,
                    "embedding": e.embedding or [],
                })

            cypher_entities = """
            MERGE (c:DocumentChunk {chunk_id: $chunk_id})
            ON CREATE SET c.content = $content,
                          c.source_document = $source_doc,
                          c.page_number = $page_number
            SET c.graph_status = $status,
                c.graph_version = $graph_version,
                c.last_processed_at = $now
            WITH c
            UNWIND $entities AS e
            MERGE (entity:Entity {name: e.name})
            ON CREATE SET entity.type = e.type,
                          entity.description = e.description,
                          entity.confidence = e.confidence,
                          entity.source_document = e.source_doc,
                          entity.source_chunk_id = e.source_chunk_id,
                          entity.page_number = e.page_number,
                          entity.graph_version = e.graph_version,
                          entity.created_at = e.created_at,
                          entity.updated_at = e.updated_at,
                          entity.embedding = e.embedding
            ON MATCH SET  entity.updated_at = e.updated_at,
                          entity.graph_version = e.graph_version,
                          entity.confidence = e.confidence
            MERGE (c)-[:EXTRACTED_TO]->(entity)
            """
            try:
                with self._mgr.driver.session() as session:
                    session.run(
                        cypher_entities,
                        chunk_id=subgraph.chunk_id,
                        content=subgraph.content,
                        source_doc=subgraph.source_doc,
                        page_number=subgraph.page_number,
                        status=subgraph.status,
                        graph_version=subgraph.graph_version,
                        now=now,
                        entities=entity_data,
                    )
                entities_added = len(valid_entities)
            except Exception as exc:
                log.error("GraphPipeline entity upsert failed for chunk '%s': %s", subgraph.chunk_id, exc)
        else:
            # Even if 0 valid entities, update DocumentChunk metadata & status
            cypher_chunk = """
            MERGE (c:DocumentChunk {chunk_id: $chunk_id})
            ON CREATE SET c.content = $content,
                          c.source_document = $source_doc,
                          c.page_number = $page_number
            SET c.graph_status = $status,
                c.graph_version = $graph_version,
                c.last_processed_at = $now
            """
            try:
                with self._mgr.driver.session() as session:
                    session.run(
                        cypher_chunk,
                        chunk_id=subgraph.chunk_id,
                        content=subgraph.content,
                        source_doc=subgraph.source_doc,
                        page_number=subgraph.page_number,
                        status=subgraph.status,
                        graph_version=subgraph.graph_version,
                        now=now,
                    )
            except Exception as exc:
                log.error("GraphPipeline chunk metadata update failed for chunk '%s': %s", subgraph.chunk_id, exc)

        # Filter relationships above confidence threshold
        valid_rels = [
            r for r in subgraph.relationships
            if getattr(r, "confidence", 1.0) >= _cfg.graph_confidence_threshold
        ]

        if valid_rels:
            rel_data = []
            for r in valid_rels:
                rel_data.append({
                    "source": r.source,
                    "target": r.target,
                    "type": r.relation_type,
                    "description": r.description,
                    "confidence": getattr(r, "confidence", 1.0),
                    "graph_version": getattr(r, "graph_version", _cfg.graph_schema_version),
                    "created_at": getattr(r, "created_at", "") or now,
                    "updated_at": getattr(r, "updated_at", "") or now,
                })

            cypher_rels = """
            UNWIND $rels AS r
            MERGE (s:Entity {name: r.source})
            MERGE (t:Entity {name: r.target})
            MERGE (s)-[rel:RELATED_TO {relation: r.type}]->(t)
            ON CREATE SET rel.type = r.type,
                          rel.description = r.description,
                          rel.confidence = r.confidence,
                          rel.graph_version = r.graph_version,
                          rel.created_at = r.created_at,
                          rel.updated_at = r.updated_at
            ON MATCH SET  rel.type = r.type,
                          rel.updated_at = r.updated_at,
                          rel.graph_version = r.graph_version,
                          rel.confidence = r.confidence
            """
            try:
                with self._mgr.driver.session() as session:
                    session.run(cypher_rels, rels=rel_data)
                relationships_added = len(valid_rels)
            except Exception as exc:
                log.error("GraphPipeline relationship upsert failed for chunk '%s': %s", subgraph.chunk_id, exc)

        return entities_added, relationships_added
