import os
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Request
from typing import List
from app.api.schemas.ingestion import IngestResponse, JobStatusResponse
from app.api.middleware.auth import require_role
from app.observability.audit import AuditLogger
from app.observability.logger import get_structured_logger
from app.utils.config import get_config
from app.graph.neo4j_manager import Neo4jManager
from app.graph.graph_builder import GraphBuilder
from app.embeddings.embedding_service import get_embedder
from app.ingestion.entity_extractor import EntityExtractor
from app.vision.vision_extractor import VisionExtractor
from app.ingestion.unified_ingestion import UnifiedIngestor
from app.ingestion.chunk_indexer import ChunkIndexer
from app.jobs.rq_manager import rq_manager
from ollama import Client as OllamaClient

log = get_structured_logger(__name__)
router = APIRouter(prefix="/ingestion", tags=["ingestion"])

@router.post("/", response_model=IngestResponse)
async def ingest_documents(
    request: Request,
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    cfg = get_config()
    neo4j = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
    ollama = OllamaClient(host=cfg.ollama_host)
    embedder = get_embedder()

    extractor = EntityExtractor(ollama, cfg.llm_model, embedder)
    builder = GraphBuilder(neo4j)
    vision_extractor = VisionExtractor(ollama, cfg.vision_model, embedder)
    ingestor = UnifiedIngestor(extractor, builder, embedder, vision_extractor=vision_extractor)
    chunk_indexer = ChunkIndexer(neo4j)

    job_id = f"job-{uuid.uuid4()}"
    processed_files = [f.filename for f in files]
    rq_manager.create_job(job_id, processed_files)

    try:
        upload_dir = os.path.join("data", "uploads", job_id)
        os.makedirs(upload_dir, exist_ok=True)

        for file in files:
            content = await file.read()
            file_path = os.path.join(upload_dir, file.filename)
            with open(file_path, "wb") as f:
                f.write(content)

        # Enqueue progressive background pipeline execution
        rq_manager.enqueue_enrichment_job(job_id, upload_dir=upload_dir)

        AuditLogger.log_action(
            user=current_user["username"],
            action="INGEST_DOCUMENTS",
            resource="ChunkVectorIndex",
            details={"files": processed_files, "job_id": job_id}
        )

        return IngestResponse(
            status="processing",
            message="Upload accepted instantly. Multimodal pipeline executing asynchronously.",
            entities_extracted=0,
            relationships_extracted=0,
            files_processed=processed_files,
            job_id=job_id,
            progress_url=f"/ingestion/jobs/{job_id}"
        )
    except Exception as e:
        log.error("ingestion_failed", error=str(e), job_id=job_id)
        rq_manager.update_job(job_id, {"status": "FAILED", "message": str(e)})
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        neo4j.close()


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    status_data = rq_manager.get_job_status(job_id)
    if not status_data:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatusResponse(**status_data)


@router.get("/jobs", response_model=List[JobStatusResponse])
async def list_jobs(
    limit: int = 20,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    jobs = rq_manager.list_jobs(limit=limit)
    return [JobStatusResponse(**j) for j in jobs]


@router.get("/documents", response_model=List[JobStatusResponse])
async def list_documents(
    limit: int = 50,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    jobs = rq_manager.list_jobs(limit=limit)
    return [JobStatusResponse(**j) for j in jobs]

