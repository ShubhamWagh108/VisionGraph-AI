"""
Tests for fast Chunk Vector Index ingestion flow and progressive enrichment schemas.
"""

import unittest
import time
from app.models.document_chunk import DocumentChunk
from app.api.schemas.ingestion import IngestResponse, JobStatusResponse
from app.jobs.rq_manager import rq_manager


class TestChunkVectorIngestion(unittest.TestCase):

    def test_document_chunk_metadata(self):
        chunk = DocumentChunk(
            chunk_id="test-chunk-1",
            source_id="source-1",
            source_type="application/pdf",
            source_name="test.pdf",
            content="Sample content",
            modality="table",
            graph_status="UNPROCESSED"
        )
        self.assertEqual(chunk.modality, "table")
        self.assertEqual(chunk.graph_status, "UNPROCESSED")
        self.assertGreater(chunk.timestamp, 0)

    def test_ingestion_schema_backward_compatibility(self):
        # Legacy response format without optional fields
        resp = IngestResponse(
            status="success",
            message="Done",
            entities_extracted=10,
            relationships_extracted=5,
            files_processed=["report.pdf"]
        )
        data = resp.model_dump()
        self.assertEqual(data["status"], "success")
        self.assertIsNone(data["job_id"])

        # Modern fast-path response with job_id
        resp_modern = IngestResponse(
            status="processing",
            message="Uploaded fast",
            entities_extracted=0,
            relationships_extracted=0,
            files_processed=["report.pdf"],
            job_id="job-123",
            progress_url="/ingestion/jobs/job-123"
        )
        data_modern = resp_modern.model_dump()
        self.assertEqual(data_modern["job_id"], "job-123")
        self.assertEqual(data_modern["progress_url"], "/ingestion/jobs/job-123")

    def test_rq_manager_tracking(self):
        job_id = "test-job-unit"
        rq_manager.create_job(job_id, ["test.pdf"])
        status = rq_manager.get_job_status(job_id)
        if status is not None:
            self.assertEqual(status["status"], "PARSING")
            self.assertEqual(status["progress"], 15)

            rq_manager.update_job(job_id, {"status": "EXTRACTING", "progress": 75})
            updated = rq_manager.get_job_status(job_id)
            self.assertEqual(updated["status"], "EXTRACTING")
            self.assertEqual(updated["progress"], 75)


if __name__ == "__main__":
    unittest.main()
