"""
app.jobs.rq_manager
===================
Manages Redis Queue (RQ) connections, job queueing, and ingestion job progress state.
"""

import json
import time
import threading
from typing import Dict, Any, Optional, List
import redis

try:
    from rq import Queue
    _RQ_AVAILABLE = True
except ImportError:
    _RQ_AVAILABLE = False

from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()


class RQManager:
    """Singleton manager for RQ queue and job progress tracking."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RQManager, cls).__new__(cls)
            cls._instance._init_connection()
        return cls._instance

    def _init_connection(self):
        self.redis_url = cfg.redis_url
        self.redis_conn = None
        self.queue = None
        self._in_memory_jobs: Dict[str, Dict[str, Any]] = {}
        self._in_memory_recent: List[str] = []
        try:
            self.redis_conn = redis.Redis.from_url(self.redis_url)
            self.redis_conn.ping()
            if _RQ_AVAILABLE:
                self.queue = Queue("ingestion_queue", connection=self.redis_conn)
            log.info("RQManager: Successfully connected to Redis / RQ.")
        except Exception as e:
            log.warning(f"RQManager: Redis/RQ connection failed ({e}). Fallback to threading background execution.")
            self.redis_conn = None

    # ── Job Status Tracking ──────────────────────────────────────────────

    def create_job(self, job_id: str, files: List[str]) -> Dict[str, Any]:
        """Initialize tracking for a new ingestion job."""
        job_data = {
            "job_id": job_id,
            "status": "PARSING",
            "progress": 15,
            "message": "Received files. Parsing layout and structural tables...",
            "files": files,
            "filename": files[0] if files else "document.pdf",
            "startedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "parser": "Docling Hi-Res",
            "embedding_model": "all-MiniLM-L6-v2",
            "chunk_count": 0,
            "entity_count": 0,
            "relationship_count": 0,
            "modality": "MULTIMODAL (TEXT/TABLE)",
            "indexing_status": "QUEUED",
            "logs": ["Job created.", "Files uploaded successfully."],
            "entities_extracted": 0,
            "relationships_extracted": 0,
            "created_at": time.time(),
            "updated_at": time.time()
        }
        self.update_job(job_id, job_data)
        return job_data

    def update_job(self, job_id: str, updates: Dict[str, Any]) -> None:
        """Update job metadata in Redis or in-memory fallback."""
        key = f"ingestion:job:{job_id}"
        current = self.get_job_status(job_id) or {}
        current.update(updates)
        current["updated_at"] = time.time()

        self._in_memory_jobs[job_id] = current
        if job_id not in self._in_memory_recent:
            self._in_memory_recent.insert(0, job_id)

        if self.redis_conn:
            try:
                self.redis_conn.setex(key, 86400, json.dumps(current))
                self.redis_conn.zadd("ingestion:recent_jobs", {job_id: time.time()})
            except Exception as e:
                log.error(f"RQManager update_job failed: {e}")
                self.redis_conn = None

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Fetch current status of an ingestion job."""
        if self.redis_conn:
            try:
                val = self.redis_conn.get(f"ingestion:job:{job_id}")
                if val:
                    return json.loads(val.decode("utf-8") if isinstance(val, bytes) else val)
            except Exception as e:
                log.error(f"RQManager get_job_status failed: {e}")
                self.redis_conn = None
        return self._in_memory_jobs.get(job_id)

    def list_jobs(self, limit: int = 20) -> List[Dict[str, Any]]:
        """List recently submitted ingestion jobs."""
        if self.redis_conn:
            try:
                job_ids = self.redis_conn.zrevrange("ingestion:recent_jobs", 0, limit - 1)
                jobs = []
                for jid in job_ids:
                    jid_str = jid.decode("utf-8") if isinstance(jid, bytes) else jid
                    status = self.get_job_status(jid_str)
                    if status:
                        jobs.append(status)
                return jobs
            except Exception as e:
                log.error(f"RQManager list_jobs failed: {e}")
                self.redis_conn = None
        return [self._in_memory_jobs[jid] for jid in self._in_memory_recent[:limit] if jid in self._in_memory_jobs]

    # ── Job Dispatching ──────────────────────────────────────────────────

    def enqueue_enrichment_job(self, job_id: str, upload_dir: str = None) -> None:
        """Dispatch background task to progressively process files and enrich chunks into KG."""
        from app.jobs.enrichment_tasks import run_progressive_enrichment

        self.update_job(job_id, {"status": "PARSING", "message": "Background worker executing multimodal pipeline..."})

        if self.queue:
            try:
                self.queue.enqueue(run_progressive_enrichment, job_id, upload_dir, job_timeout=3600)
                log.info(f"RQManager: Enqueued enrichment job '{job_id}' in RQ.")
                return
            except Exception as e:
                log.warning(f"RQ enqueue failed ({e}), falling back to background thread.")

        # Threading fallback
        def _runner():
            try:
                run_progressive_enrichment(job_id, upload_dir)
            except Exception as exc:
                log.error(f"Threaded enrichment runner failed for '{job_id}': {exc}")
                self.update_job(job_id, {"status": "FAILED", "message": str(exc)})

        t = threading.Thread(target=_runner, daemon=True)
        t.start()
        log.info(f"RQManager: Started enrichment job '{job_id}' via background thread.")


rq_manager = RQManager()
