"""
app.jobs.enrichment_tasks
=========================
Background RQ worker tasks for progressive Knowledge Graph enrichment.
"""

import os
from typing import List
from ollama import Client as OllamaClient
from app.utils.config import get_config
from app.utils.logger import get_logger
from app.graph.neo4j_manager import Neo4jManager
from app.graph.graph_builder import GraphBuilder
from app.embeddings.embedding_service import get_embedder
from app.ingestion.entity_extractor import EntityExtractor
from app.vision.vision_extractor import VisionExtractor
from app.ingestion.chunk_indexer import ChunkIndexer
from app.ingestion.unified_ingestion import UnifiedIngestor
from app.jobs.rq_manager import rq_manager
from app.retrieval.chunk_store import chunk_store

log = get_logger(__name__)


def run_progressive_enrichment(job_id: str, upload_dir: str = None) -> None:
    """Progressively process document chunks into vector indexes and Knowledge Graph."""
    log.info(f"EnrichmentTask: Starting asynchronous multimodal pipeline for job '{job_id}'...")
    rq_manager.update_job(job_id, {
        "status": "PARSING",
        "progress": 25,
        "message": "Parsing layout and extracting tables..."
    })

    cfg = get_config()
    neo4j = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)

    try:
        ollama = OllamaClient(host=cfg.ollama_host)
        embedder = get_embedder()
        builder = GraphBuilder(neo4j)
        extractor = EntityExtractor(ollama, cfg.llm_model, embedder)
        vision_extractor = VisionExtractor(ollama, cfg.vision_model, embedder)
        ingestor = UnifiedIngestor(extractor, builder, embedder, vision_extractor=vision_extractor)
        chunk_indexer = ChunkIndexer(neo4j)

        try:
            builder.setup_chunk_vector_index()
        except Exception as exc:
            log.warning(f"Neo4j offline or unreachable during setup_chunk_vector_index: {exc}")

        if not upload_dir:
            upload_dir = os.path.join("data", "uploads", job_id)

        all_chunks = []
        if os.path.exists(upload_dir):
            files = os.listdir(upload_dir)
            for fname in files:
                fpath = os.path.join(upload_dir, fname)
                if os.path.isfile(fpath):
                    with open(fpath, "rb") as f:
                        content = f.read()
                    file_chunks = ingestor.load_and_embed_chunks(content, fname)
                    all_chunks.extend(file_chunks)

        rq_manager.update_job(job_id, {
            "status": "CHUNKING",
            "progress": 45,
            "message": f"Document split into {len(all_chunks)} chunks.",
            "chunk_count": len(all_chunks)
        })

        rq_manager.update_job(job_id, {
            "status": "EMBEDDING",
            "progress": 65,
            "message": "Generated dense vector embeddings for chunks."
        })

        rq_manager.update_job(job_id, {
            "status": "VECTOR_INDEXING",
            "progress": 75,
            "message": "Indexing chunks in Neo4j vector store..."
        })

        if all_chunks:
            # Always populate the in-memory chunk store first (works offline)
            chunk_dicts = []
            for c in all_chunks:
                chunk_dicts.append({
                    "chunk_id": c.chunk_id,
                    "content": c.content,
                    "source_name": c.source_name,
                    "section_name": getattr(c, 'section_name', '') or '',
                    "page_number": getattr(c, 'page_number', 0) or 0,
                    "modality": getattr(c, 'modality', 'text') or 'text',
                    "embedding": c.embedding or [],
                    "job_id": job_id,
                })
            chunk_store.add_chunks(chunk_dicts)
            log.info(f"InMemoryChunkStore: stored {len(chunk_dicts)} chunks for offline retrieval.")

            try:
                chunk_indexer.index_chunks(all_chunks, job_id=job_id)
            except Exception as exc:
                log.warning(f"Neo4j indexing skipped (offline): {exc}")
            rq_manager.update_job(job_id, {
                "indexing_status": "INDEXED (wRRF & KG)"
            })

        rq_manager.update_job(job_id, {
            "status": "EXTRACTING",
            "progress": 85,
            "message": "Extracting entities and relationships into Knowledge Graph..."
        })

        total_entities = 0
        total_relationships = 0

        # Loop until no unprocessed chunks remain for this job
        try:
            while True:
                chunks = chunk_indexer.get_unprocessed_chunks(job_id=job_id, limit=10)
                if not chunks:
                    break

                for chunk in chunks:
                    chunk_id = chunk["chunk_id"]
                    source_name = chunk.get("source_name", "Document")
                    section = chunk.get("section_name", "")
                    modality = chunk.get("modality", "text")
                    content = chunk.get("content", "")

                    chunk_indexer.update_chunk_status(chunk_id, "PROCESSING")

                    provenance = f"[Source: {source_name}" + (f" {section}]" if section else "]")

                    try:
                        if modality == "image":
                            entities, relationships = vision_extractor.extract(content, source_doc=provenance)
                        else:
                            entities, relationships = extractor.extract(content, source_doc=provenance)

                        if entities:
                            builder.add_entities_batch(entities)
                        if relationships:
                            builder.add_relationships_batch(relationships)

                        # Link Chunk to extracted Entities
                        with neo4j.driver.session() as session:
                            for ent in entities:
                                session.run("""
                                MATCH (c:DocumentChunk {chunk_id: $chunk_id})
                                MATCH (e:Entity {id: $entity_id})
                                MERGE (c)-[:EXTRACTED_TO]->(e)
                                """, chunk_id=chunk_id, entity_id=ent.id)

                        total_entities += len(entities)
                        total_relationships += len(relationships)
                        chunk_indexer.update_chunk_status(chunk_id, "EXTRACTED")

                        # Update incremental progress
                        rq_manager.update_job(job_id, {
                            "entities_extracted": total_entities,
                            "relationships_extracted": total_relationships
                        })

                    except Exception as exc:
                        log.error(f"EnrichmentTask failed for chunk '{chunk_id}': {exc}")
                        chunk_indexer.update_chunk_status(chunk_id, "FAILED")
        except Exception as exc:
            log.warning(f"Graph extraction bypassed or offline: {exc}")

        status_label = "COMPLETED" if total_entities > 0 else "COMPLETED (RAM ONLY - GRAPH OFFLINE)"
        msg = (
            f"Enrichment complete. Extracted {total_entities} entities and {total_relationships} relationships into Neo4j."
            if total_entities > 0 else
            "Chunks indexed in RAM. Knowledge Graph extraction bypassed (Neo4j offline)."
        )

        rq_manager.update_job(job_id, {
            "status": status_label,
            "progress": 100,
            "message": msg,
            "entities_extracted": total_entities,
            "relationships_extracted": total_relationships,
            "entity_count": total_entities,
            "relationship_count": total_relationships
        })
        log.info(f"EnrichmentTask: Finished pipeline for job '{job_id}' (status={status_label}).")

    except Exception as e:
        log.error(f"EnrichmentTask error for job '{job_id}': {e}")
        rq_manager.update_job(job_id, {
            "status": "FAILED (GRAPH OFFLINE)",
            "progress": 100,
            "message": f"Pipeline execution failed: {str(e)}",
            "entity_count": 0,
            "relationship_count": 0
        })
    finally:
        neo4j.close()
