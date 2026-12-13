"""
app.graph.infrastructure
========================
Enterprise runtime infrastructure verification and initialization for Neo4j GraphRAG.
Handles explicit connection validation, idempotent constraint creation, and vector/full-text indexing.
"""

import time
from typing import Dict, Any, List
from neo4j.exceptions import AuthError, ServiceUnavailable, ClientError
from app.graph.neo4j_manager import Neo4jManager
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)


class GraphInfrastructureManager:
    """Manages database runtime validation, constraints, and index initialization."""

    @staticmethod
    def validate_connection(cfg: Any = None) -> Dict[str, Any]:
        """Perform startup verification of Neo4j Bolt connection, auth, and database accessibility."""
        if cfg is None:
            cfg = get_config()

        status_report = {
            "bolt_status": "FAIL",
            "http_status": "FAIL",
            "auth_status": "FAIL",
            "database_status": "FAIL",
            "status_message": "Disconnected",
            "neo4j_version": "N/A",
            "database_name": "neo4j"
        }

        log.info(f"[Runtime Verification] Attempting Neo4j connection to {cfg.neo4j_uri}...")

        try:
            mgr = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
            with mgr.driver.session() as session:
                res = session.run("CALL dbms.components() YIELD name, versions RETURN name, versions[0] AS ver").single()
                ver = res["ver"] if res else "Unknown"
                status_report["neo4j_version"] = ver
                status_report["bolt_status"] = "PASS"
                status_report["auth_status"] = "PASS"
                status_report["database_status"] = "PASS"
                status_report["status_message"] = "Connected"
                log.info(f"[Runtime Verification] Status: Connected | Version: {ver}")
            mgr.close()
        except AuthError as exc:
            status_report["bolt_status"] = "PASS"
            status_report["auth_status"] = "FAIL"
            status_report["status_message"] = "Authentication Failed"
            log.error(f"[Runtime Verification] Status: Authentication Failed | Error: {exc}")
        except ServiceUnavailable as exc:
            status_report["bolt_status"] = "FAIL"
            status_report["status_message"] = "Disconnected"
            log.warning(
                f"[Runtime Verification] Status: Disconnected | Bolt connection unavailable at {cfg.neo4j_uri}. "
                "Ensure Neo4j is installed and running."
            )
        except ClientError as exc:
            status_report["bolt_status"] = "PASS"
            status_report["auth_status"] = "PASS"
            status_report["database_status"] = "FAIL"
            status_report["status_message"] = "Database Missing"
            log.error(f"[Runtime Verification] Status: Database Missing | Error: {exc}")
        except Exception as exc:
            status_report["status_message"] = f"Error: {str(exc)}"
            log.error(f"[Runtime Verification] Unexpected infrastructure failure: {exc}")

        return status_report

    @staticmethod
    def initialize_schema(mgr: Neo4jManager) -> Dict[str, List[str]]:
        """Automatically initialize constraints and indexes idempotently."""
        report = {
            "constraints_created": [],
            "indexes_created": [],
            "existing_reused": [],
            "errors": []
        }

        constraints = [
            ("entity_id_unique", "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE"),
            ("chunk_id_unique", "CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (c:DocumentChunk) REQUIRE c.chunk_id IS UNIQUE")
        ]

        cfg = get_config()
        dim = getattr(cfg, "embedding_dim", 384)
        indexes = [
            (
                cfg.vector_index_name,
                f"CREATE VECTOR INDEX {cfg.vector_index_name} IF NOT EXISTS FOR (e:Entity) ON (e.embedding) OPTIONS {{ indexConfig: {{ `vector.dimensions`: {dim}, `vector.similarity_function`: 'cosine' }} }}"
            ),
            (
                cfg.chunk_vector_index_name,
                f"CREATE VECTOR INDEX {cfg.chunk_vector_index_name} IF NOT EXISTS FOR (c:DocumentChunk) ON (c.embedding) OPTIONS {{ indexConfig: {{ `vector.dimensions`: {dim}, `vector.similarity_function`: 'cosine' }} }}"
            ),
            (
                "entity_name_idx",
                "CREATE FULLTEXT INDEX entity_name_idx IF NOT EXISTS FOR (e:Entity) ON EACH [e.name, e.description]"
            ),
            (
                "chunk_text_idx",
                "CREATE FULLTEXT INDEX chunk_text_idx IF NOT EXISTS FOR (c:DocumentChunk) ON EACH [c.content]"
            )
        ]

        try:
            with mgr.driver.session() as session:
                # Run constraints
                for name, cypher in constraints:
                    try:
                        session.run(cypher)
                        report["constraints_created"].append(name)
                        log.info(f"[Schema Init] Constraint verified: {name}")
                    except Exception as e:
                        report["errors"].append(f"Constraint {name}: {str(e)}")
                        log.error(f"[Schema Init] Constraint creation failed for {name}: {e}")

                # Run indexes
                for name, cypher in indexes:
                    try:
                        session.run(cypher)
                        report["indexes_created"].append(name)
                        log.info(f"[Schema Init] Index verified: {name}")
                    except Exception as e:
                        report["errors"].append(f"Index {name}: {str(e)}")
                        log.error(f"[Schema Init] Index creation failed for {name}: {e}")
        except Exception as exc:
            log.error(f"[Schema Init] Schema initialization session failed: {exc}")
            report["errors"].append(str(exc))

        return report
