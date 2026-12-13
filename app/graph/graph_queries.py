"""
app.graph.graph_queries
=======================
Read-only query operations against the Neo4j knowledge graph.

Responsibilities:
  - Check vector index status.
  - Execute the primary vector search (db.index.vector.queryNodes).
  - Execute the keyword CONTAINS fallback search.
  - Execute multi-hop entity traversal.
  - Expose graph statistics.
"""

from __future__ import annotations

from typing import Dict, List

from app.graph.neo4j_manager import Neo4jManager
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class GraphQueries:
    """Encapsulates all read (MATCH / CALL) operations for the knowledge graph.

    Args:
        manager: An open :class:`Neo4jManager` instance.
    """

    def __init__(self, manager: Neo4jManager) -> None:
        self._mgr = manager

    # ------------------------------------------------------------------
    # Index status
    # ------------------------------------------------------------------

    def vector_index_exists(self) -> bool:
        """Return True if the vector index is present and ONLINE.

        Uses ``SHOW VECTOR INDEXES`` introduced in Neo4j 5.11.  Returns
        False gracefully on older versions or connection errors.
        """
        try:
            with self._mgr.driver.session() as session:
                result = session.run(
                    "SHOW VECTOR INDEXES WHERE name = $name",
                    name=_cfg.vector_index_name,
                )
                rows = list(result)
                if not rows:
                    return False
                state = rows[0].get("state", "")
                online = state == "ONLINE"
                log.debug("Vector index '%s' state: %s", _cfg.vector_index_name, state)
                return online
        except Exception as exc:
            log.debug("vector_index_exists check failed: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Graph statistics
    # ------------------------------------------------------------------

    def get_statistics(self) -> Dict[str, int]:
        """Return a dict with node_count, relationship_count, embedded_count."""
        if not self._mgr or not self._mgr.driver:
            return {"node_count": 0, "relationship_count": 0, "embedded_count": 0}
        try:
            with self._mgr.driver.session() as session:
                node_count = session.run(
                    "MATCH (n) RETURN count(n) AS c"
                ).single()["c"]
                rel_count = session.run(
                    "MATCH ()-[r]->() RETURN count(r) AS c"
                ).single()["c"]
                emb_count = session.run(
                    "MATCH (e:Entity) WHERE e.embedding IS NOT NULL "
                    "AND size(e.embedding) > 0 RETURN count(e) AS c"
                ).single()["c"]
            return {
                "node_count": node_count,
                "relationship_count": rel_count,
                "embedded_count": emb_count,
            }
        except Exception as exc:
            log.debug("get_statistics failed: %s", exc)
            return {"node_count": 0, "relationship_count": 0, "embedded_count": 0}

    def fetch_all_entities(self) -> List[Dict]:
        """Fetch the full entity corpus from Neo4j for BM25 index building."""
        if not self._mgr or not self._mgr.driver:
            return []
        try:
            with self._mgr.driver.session() as session:
                result = session.run(
                    """
                    MATCH (e:Entity)
                    RETURN e.name         AS name,
                           e.description  AS description,
                           e.source_doc   AS source_doc,
                           e.source_chunk AS source_chunk,
                           e.type         AS type
                    """
                )
                rows = [dict(r) for r in result]
            log.debug("fetch_all_entities: returned %d entities for BM25 index", len(rows))
            return rows
        except Exception as exc:
            log.debug("fetch_all_entities failed: %s", exc)
            return []


    # ------------------------------------------------------------------
    # Primary retrieval: vector search
    # ------------------------------------------------------------------

    def vector_search(
        self,
        query_embedding: List[float],
        top_k: int | None = None,
    ) -> List[Dict]:
        """Semantic search via ``db.index.vector.queryNodes``."""
        if not self._mgr or not self._mgr.driver:
            return []
        k = top_k if top_k is not None else _cfg.vector_top_k
        try:
            with self._mgr.driver.session() as session:
                result = session.run(
                    """
                    CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
                    YIELD node, score
                    RETURN node.name         AS name,
                           node.description  AS description,
                           node.source_doc   AS source,
                           node.source_chunk AS chunk,
                           node.type         AS type,
                           score             AS similarity_score
                    ORDER BY score DESC
                    """,
                    index_name=_cfg.vector_index_name,
                    top_k=k,
                    embedding=query_embedding,
                )
                rows = [dict(r) for r in result]
            log.debug("vector_search returned %d results (top_k=%d)", len(rows), k)
            return rows
        except Exception as exc:
            log.debug("vector_search failed: %s", exc)
            return []

    # ------------------------------------------------------------------
    # Fallback retrieval: keyword CONTAINS
    # ------------------------------------------------------------------

    def keyword_search(self, query: str, limit: int = 10) -> List[Dict]:
        """Substring match fallback when the vector index is unavailable."""
        if not self._mgr or not self._mgr.driver:
            return []
        try:
            with self._mgr.driver.session() as session:
                result = session.run(
                    """
                    MATCH (e:Entity)
                    WHERE toLower(e.name) CONTAINS toLower($kw)
                       OR toLower(e.description) CONTAINS toLower($kw)
                    RETURN e.name         AS name,
                           e.description  AS description,
                           e.source_doc   AS source,
                           e.source_chunk AS chunk,
                           e.type         AS type,
                           0.5            AS similarity_score
                    LIMIT $limit
                    """,
                    kw=query,
                    limit=limit,
                )
                rows = [dict(r) for r in result]
            log.debug("keyword_search('%s') returned %d results", query, len(rows))
            return rows
        except Exception as exc:
            log.debug("keyword_search failed: %s", exc)
            return []

    # ------------------------------------------------------------------
    # Multi-hop traversal
    # ------------------------------------------------------------------

    def find_related_entities(
        self,
        entity_name: str,
        hops: int = 2,
        limit: int = 20,
    ) -> List[Dict]:
        """Traverse the graph up to *hops* away from *entity_name*."""
        if not self._mgr or not self._mgr.driver:
            return []
        try:
            with self._mgr.driver.session() as session:
                result = session.run(
                    f"""
                    MATCH path = (start:Entity)-[*1..{hops}]-(related:Entity)
                    WHERE toLower(coalesce(start.name, '')) CONTAINS toLower($name)
                       OR toLower(coalesce(start.description, '')) CONTAINS toLower($name)
                    RETURN related.name         AS name,
                           related.description  AS description,
                           related.source_doc   AS source,
                           related.source_chunk AS chunk,
                           [r IN relationships(path) | r.description] AS path_descriptions
                    LIMIT {limit}
                    """,
                    name=entity_name,
                )
                rows = [dict(r) for r in result]
            log.debug(
                "find_related_entities('%s', hops=%d) returned %d results",
                entity_name, hops, len(rows),
            )
            return rows
        except Exception as exc:
            log.debug("find_related_entities failed: %s", exc)
            return []
