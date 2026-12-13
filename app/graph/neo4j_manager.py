"""
app.graph.neo4j_manager
=======================
Low-level Neo4j driver lifecycle management.

Responsibilities:
  - Open and close the Bolt connection.
  - Verify connectivity on startup.
  - Expose ``driver`` for use by GraphBuilder and GraphQueries.
  - Implement context-manager protocol for safe resource cleanup.

No Cypher queries live here — those belong in graph_builder.py and
graph_queries.py so concerns remain separated.
"""

from __future__ import annotations

from neo4j import GraphDatabase, Driver

from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)


class Neo4jManager:
    """Manages the lifecycle of a Neo4j Bolt driver connection.

    Intended to be instantiated per-request in Streamlit (connection pooling
    is handled transparently by the neo4j driver) or once in long-running
    batch processes.

    Example::

        with Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password) as mgr:
            builder = GraphBuilder(mgr)
            builder.add_entity(entity)
    """

    def __init__(self, uri: str, user: str, password: str) -> None:
        log.debug("Opening Neo4j connection: %s", uri)
        self.driver: Driver = GraphDatabase.driver(uri, auth=(user, password))

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def verify(self) -> bool:
        """Verify the connection is alive.

        Returns:
            True on success; False on failure.
        """
        try:
            self.driver.verify_connectivity()
            log.debug("Neo4j connectivity verified")
            return True
        except Exception as exc:
            log.error("Neo4j connectivity check failed: %s", exc)
            return False

    def close(self) -> None:
        """Close the underlying Bolt connection pool."""
        self.driver.close()
        log.debug("Neo4j connection closed")

    def clear_graph(self) -> None:
        """Delete all nodes and relationships — use with caution."""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        log.warning("Graph cleared — all nodes and relationships deleted")

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "Neo4jManager":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Factory from config
    # ------------------------------------------------------------------

    @classmethod
    def from_config(cls) -> "Neo4jManager":
        """Construct a manager using the central :func:`get_config` values."""
        cfg = get_config()
        return cls(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
