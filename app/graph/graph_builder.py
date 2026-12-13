"""
app.graph.graph_builder
=======================
Write operations against the Neo4j knowledge graph.

Responsibilities:
  - Upsert Entity nodes (MERGE on id), storing all properties including embedding.
  - Upsert RELATES_TO relationships between entity pairs.
  - Create / verify the Neo4j vector index (idempotent).
"""

from __future__ import annotations

from app.graph.neo4j_manager import Neo4jManager
from app.models.entity import Entity
from app.models.relationship import Relationship
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class GraphBuilder:
    """Encapsulates all write (MERGE / CREATE) operations for the knowledge graph.

    Args:
        manager: An open :class:`Neo4jManager` instance.
    """

    def __init__(self, manager: Neo4jManager) -> None:
        self._mgr = manager

    # ------------------------------------------------------------------
    # Vector index management
    # ------------------------------------------------------------------

    def setup_vector_index(self) -> bool:
        """Create the entity_embedding vector index if it doesn't exist.

        Uses ``IF NOT EXISTS`` so repeated calls are safe (idempotent).
        Requires Neo4j 5.11+.

        Returns:
            True if the operation succeeded (index created or already present).
        """
        idx = _cfg.vector_index_name
        dim = _cfg.embedding_dim
        cypher = (
            f"CREATE VECTOR INDEX {idx} IF NOT EXISTS "
            f"FOR (e:Entity) ON (e.embedding) "
            f"OPTIONS {{ indexConfig: {{ "
            f"`vector.dimensions`: {dim}, "
            f"`vector.similarity_function`: 'cosine' "
            f"}} }}"
        )
        try:
            with self._mgr.driver.session() as session:
                session.run(cypher)
            log.info("Vector index '%s' created / verified (dim=%d)", idx, dim)
            return True
        except Exception as exc:
            log.error("Failed to create vector index '%s': %s", idx, exc)
            return False

    def setup_chunk_vector_index(self) -> bool:
        """Create the chunk_embedding_index vector index if it doesn't exist.

        Uses ``IF NOT EXISTS`` so repeated calls are safe (idempotent).
        Requires Neo4j 5.11+.

        Returns:
            True if the operation succeeded (index created or already present).
        """
        idx = _cfg.chunk_vector_index_name
        dim = _cfg.embedding_dim
        cypher = (
            f"CREATE VECTOR INDEX {idx} IF NOT EXISTS "
            f"FOR (c:DocumentChunk) ON (c.embedding) "
            f"OPTIONS {{ indexConfig: {{ "
            f"`vector.dimensions`: {dim}, "
            f"`vector.similarity_function`: 'cosine' "
            f"}} }}"
        )
        try:
            with self._mgr.driver.session() as session:
                session.run(cypher)
            log.info("Chunk vector index '%s' created / verified (dim=%d)", idx, dim)
            return True
        except Exception as exc:
            log.error("Failed to create chunk vector index '%s': %s", idx, exc)
    def setup_multimodal_indices(self) -> bool:
        """Create specialized vector indices for tables and visuals."""
        success = self.setup_chunk_vector_index()
        table_idx = getattr(_cfg, "table_embedding_index_name", "table_embedding_index")
        visual_idx = getattr(_cfg, "visual_clip_index_name", "visual_clip_index")
        text_dim = getattr(_cfg, "text_embedding_dim", _cfg.embedding_dim)
        visual_dim = getattr(_cfg, "visual_embedding_dim", 512)

        queries = [
            (table_idx, text_dim, "DocumentChunk"),
            (visual_idx, visual_dim, "DocumentChunk"),
        ]
        try:
            with self._mgr.driver.session() as session:
                for idx_name, dim, label in queries:
                    cypher = (
                        f"CREATE VECTOR INDEX {idx_name} IF NOT EXISTS "
                        f"FOR (n:{label}) ON (n.embedding) "
                        f"OPTIONS {{ indexConfig: {{ "
                        f"`vector.dimensions`: {dim}, "
                        f"`vector.similarity_function`: 'cosine' "
                        f"}} }}"
                    )
                    session.run(cypher)
                    log.info("Multimodal vector index '%s' created/verified (dim=%d)", idx_name, dim)
            return success
        except Exception as exc:
            log.warning("Could not setup multimodal vector indices in Neo4j (%s)", exc)
            return success
    # Write operations
    # ------------------------------------------------------------------

    def add_entity(self, entity: Entity) -> None:
        """Upsert an Entity node into Neo4j.

        Uses MERGE on ``id`` so re-ingesting the same document is safe.
        The embedding is stored as a Neo4j list property to enable vector
        index queries.

        Args:
            entity: Populated :class:`Entity` dataclass (embedding may be None).
        """
        with self._mgr.driver.session() as session:
            session.run(
                """
                MERGE (e:Entity {id: $id})
                SET e.name        = $name,
                    e.type        = $entity_type,
                    e.description = $description,
                    e.source_doc  = $source_doc,
                    e.source_chunk = $source_chunk,
                    e.embedding   = $embedding
                """,
                id=entity.id,
                name=entity.name,
                entity_type=entity.entity_type,
                description=entity.description,
                source_doc=entity.source_doc,
                source_chunk=entity.source_chunk,
                embedding=entity.embedding or [],
            )
        log.debug("Upserted entity: %s [%s]", entity.name, entity.id)

    def add_relationship(self, rel: Relationship) -> None:
        """Upsert a RELATES_TO edge between two existing Entity nodes.

        Silently skips if either endpoint does not exist in the graph (the
        MATCH will simply find no rows and the MERGE never fires).

        Args:
            rel: Populated :class:`Relationship` dataclass.
        """
        with self._mgr.driver.session() as session:
            session.run(
                """
                MATCH (a:Entity {name: $source})
                MATCH (b:Entity {name: $target})
                MERGE (a)-[r:RELATES_TO {type: $rel_type}]->(b)
                SET r.description = $description,
                    r.source_doc  = $source_doc
                """,
                source=rel.source,
                target=rel.target,
                rel_type=rel.relation_type,
                description=rel.description,
                source_doc=rel.source_doc,
            )
        log.debug(
            "Upserted relationship: %s -[%s]-> %s",
            rel.source, rel.relation_type, rel.target,
        )

    def add_entities_batch(self, entities: list[Entity]) -> None:
        """Convenience wrapper to upsert multiple entities sequentially.

        Args:
            entities: List of :class:`Entity` objects to persist.
        """
        for entity in entities:
            self.add_entity(entity)
        log.info("Batch upserted %d entities", len(entities))

    def add_relationships_batch(self, relationships: list[Relationship]) -> None:
        """Convenience wrapper to upsert multiple relationships sequentially.

        Args:
            relationships: List of :class:`Relationship` objects to persist.
        """
        for rel in relationships:
            self.add_relationship(rel)
        log.info("Batch upserted %d relationships", len(relationships))
