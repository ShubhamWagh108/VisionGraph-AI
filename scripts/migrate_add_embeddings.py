"""
scripts/migrate_add_embeddings.py
==================================
Back-fill sentence-transformer embeddings for Entity nodes that were ingested
BEFORE the semantic vector search upgrade, then create the vector index.

This script runs standalone (no Streamlit) and uses the app packages directly.
Run from the project root (knowledge-intelligence-platform/):

    # Dry run — prints entities without writing:
    python scripts/migrate_add_embeddings.py --dry-run

    # Live run with defaults from .env or environment:
    python scripts/migrate_add_embeddings.py

    # Custom credentials:
    python scripts/migrate_add_embeddings.py \\
        --uri bolt://myhost:7687 --user neo4j --password secret
"""

from __future__ import annotations

import argparse
import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List, Dict

from neo4j import GraphDatabase
from sentence_transformers import SentenceTransformer

from app.utils.config import get_config

_cfg = get_config()

BATCH_SIZE = 64  # nodes processed per round-trip


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_model(model_name: str) -> SentenceTransformer:
    print(f"[migrate] Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    print(f"[migrate] Model loaded — embedding dimension: {_cfg.embedding_dim}")
    return model


def _entity_text(name: str, description: str) -> str:
    """Canonical text representation — must match Embedder.entity_text()."""
    parts = [p for p in (name, description) if p and p.strip()]
    return " ".join(parts)


def _fetch_missing(driver) -> List[Dict]:
    """Return all Entity nodes that have no (or empty) embedding."""
    with driver.session() as session:
        result = session.run(
            """
            MATCH (e:Entity)
            WHERE e.embedding IS NULL OR size(e.embedding) = 0
            RETURN e.id AS id, e.name AS name, e.description AS description
            """
        )
        return [dict(r) for r in result]


def _write_embedding(driver, entity_id: str, embedding: List[float]) -> None:
    with driver.session() as session:
        session.run(
            "MATCH (e:Entity {id: $id}) SET e.embedding = $embedding",
            id=entity_id,
            embedding=embedding,
        )


def _create_index(driver) -> None:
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
    with driver.session() as session:
        session.run(cypher)
    print(f"[migrate] Vector index '{idx}' created / verified (dim={dim})")


# ---------------------------------------------------------------------------
# Migration runner
# ---------------------------------------------------------------------------

def run_migration(
    uri: str,
    user: str,
    password: str,
    dry_run: bool = False,
) -> None:
    print(f"[migrate] Connecting to Neo4j at {uri}…")
    driver = GraphDatabase.driver(uri, auth=(user, password))

    try:
        driver.verify_connectivity()
        print("[migrate] Connection successful.")
    except Exception as exc:
        print(f"[migrate] ERROR: Cannot connect to Neo4j — {exc}")
        sys.exit(1)

    entities = _fetch_missing(driver)
    total = len(entities)
    print(f"[migrate] Found {total} entity/entities without embeddings.")

    if total == 0:
        print("[migrate] Nothing to migrate — all entities already have embeddings.")
        if not dry_run:
            _create_index(driver)
        driver.close()
        return

    if dry_run:
        print("[migrate] DRY RUN — entities that would be updated:")
        for e in entities:
            print(f"  • [{e['id']}] {e['name']}")
        driver.close()
        print("[migrate] Dry run complete. Re-run without --dry-run to apply.")
        return

    # Embed and write back
    model = _load_model(_cfg.embedding_model)
    texts = [_entity_text(e.get("name", ""), e.get("description", "")) for e in entities]

    print(f"[migrate] Computing {total} embeddings (batch_size={BATCH_SIZE})…")
    all_vecs = model.encode(
        texts,
        normalize_embeddings=True,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
    )

    print("[migrate] Writing embeddings to Neo4j…")
    for entity, vec in zip(entities, all_vecs):
        _write_embedding(driver, entity["id"], vec.tolist())

    print(f"[migrate] ✅ Updated {total} entities with embeddings.")

    try:
        _create_index(driver)
    except Exception as exc:
        print(f"[migrate] WARNING: Could not create vector index — {exc}")
        print("          Ensure you are running Neo4j 5.11+.")

    driver.close()
    print("[migrate] Migration complete.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Back-fill embeddings for existing Entity nodes in Neo4j."
    )
    parser.add_argument(
        "--uri",
        default=_cfg.neo4j_uri,
        help=f"Neo4j Bolt URI (default from config: {_cfg.neo4j_uri})",
    )
    parser.add_argument(
        "--user",
        default=_cfg.neo4j_user,
        help=f"Neo4j username (default from config: {_cfg.neo4j_user})",
    )
    parser.add_argument(
        "--password",
        default=_cfg.neo4j_password,
        help="Neo4j password (default from config / NEO4J_PASSWORD env var)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List entities that would be updated without making any changes.",
    )
    args = parser.parse_args()
    run_migration(
        uri=args.uri,
        user=args.user,
        password=args.password,
        dry_run=args.dry_run,
    )
