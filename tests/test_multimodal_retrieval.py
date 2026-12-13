"""
tests.test_multimodal_retrieval
===============================
Unit and integration tests validating the Enterprise Multimodal Retrieval Architecture.
"""

import os
import time
import pytest

# Ensure testing uses mock models to run sub-second without network dependency
os.environ["TEXT_EMBEDDING_MODEL"] = "mock-bge"
os.environ["VISUAL_EMBEDDING_MODEL"] = "mock-clip"

from app.models.retrieval_object import RetrievalObject
from app.models.document_chunk import DocumentChunk
from app.embeddings.embedding_factory import embedding_factory
from app.ingestion.layout_parser import LayoutParser
from app.ingestion.routers.modality_router import ModalityRouter
from app.retrieval.query_planner import QueryPlanner
from app.retrieval.fusion.wrrf_fusion import wRRFFusion
from app.retrieval.backend.neo4j_store import Neo4jVectorStore
from app.retrieval.multimodal_retriever import MultimodalRetriever


def test_retrieval_object_compatibility():
    """Verify DocumentChunk inherits from RetrievalObject with multimodal fields."""
    chunk = DocumentChunk(
        chunk_id="c123",
        source_id="s456",
        source_type="application/pdf",
        source_name="report.pdf",
        content="Table 1: Revenue $10M",
        modality="table",
        section_name="Financials",
        page_number=4
    )
    assert isinstance(chunk, RetrievalObject)
    assert chunk.modality == "table"
    assert chunk.page_number == 4
    assert chunk.section_name == "Financials"


def test_embedding_factory():
    """Verify singleton embedding factory loads text and visual embedders."""
    t_embedder = embedding_factory.get_text_embedder()
    v_embedder = embedding_factory.get_visual_embedder()
    
    vec = t_embedder.embed_text("test query")
    assert isinstance(vec, list)
    assert len(vec) > 0


def test_layout_parser():
    """Verify LayoutParser decomposes markdown into structured modality items."""
    md = """# Architecture Overview

This is the system description.

| Component | Status |
|---|---|
| API | Active |

![System Workflow](workflow.png)
"""
    objs = LayoutParser.parse_markdown(md, source_id="s1", source_name="arch.md", source_type="application/pdf")
    assert len(objs) == 4
    mods = {o.modality for o in objs}
    assert "heading" in mods
    assert "paragraph" in mods
    assert "table" in mods
    assert "diagram" in mods


def test_modality_router():
    """Verify ModalityRouter assigns embeddings and groups by vector index."""
    objs = [
        RetrievalObject(chunk_id="1", source_id="s", source_type="text", source_name="d", content="text", modality="paragraph"),
        RetrievalObject(chunk_id="2", source_id="s", source_type="text", source_name="d", content="table grid", modality="table"),
        RetrievalObject(chunk_id="3", source_id="s", source_type="text", source_name="d", content="figure chart", modality="chart"),
    ]
    grouped = ModalityRouter.process_objects(objs)
    assert all(o.embedding is not None for o in objs)
    assert len(grouped) == 3


def test_query_planner():
    """Verify dynamic intent classification and weight adjustments."""
    w_text = QueryPlanner.plan_weights("explain general setup")
    assert w_text["text"] == 1.0 and w_text["visual"] == 1.0

    w_vis = QueryPlanner.plan_weights("show me the architecture diagram chart")
    assert w_vis["visual"] == 2.5

    w_tbl = QueryPlanner.plan_weights("what is the revenue breakdown table in excel")
    assert w_tbl["table"] == 2.5


def test_wrrf_fusion():
    """Verify weighted RRF scores candidates appearing across multiple lists higher."""
    mod_results = {
        "text": [{"id": "doc_a", "content": "A"}, {"id": "doc_b", "content": "B"}],
        "visual": [{"id": "doc_c", "content": "C"}, {"id": "doc_a", "content": "A"}]
    }
    weights = {"text": 1.0, "visual": 2.0}
    fused = wRRFFusion.fuse(mod_results, weights, k=60)
    
    assert fused[0]["id"] == "doc_a"  # Appeared in both, visual boosted
    assert "text" in fused[0]["sources"] and "visual" in fused[0]["sources"]


def test_multimodal_retriever_sla():
    """Verify MultimodalRetriever parallel search completes within 300ms SLA."""
    backend = Neo4jVectorStore(driver=None)  # Uses in-memory fallback
    # Seed mock data
    backend.insert_vectors("chunk_embedding_index", [{"id": "1", "embedding": [0.1]*384, "content": "text item", "modality": "paragraph"}])
    backend.insert_vectors("table_embedding_index", [{"id": "2", "embedding": [0.1]*384, "content": "table item", "modality": "table"}])
    backend.insert_vectors("visual_clip_index", [{"id": "3", "embedding": [0.1]*512, "content": "visual item", "modality": "chart"}])

    retriever = MultimodalRetriever(backend)
    
    t0 = time.perf_counter()
    results = retriever.search("show me table and chart", top_k=5)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    
    assert len(results) > 0
    assert elapsed_ms < 300.0, f"Retrieval took {elapsed_ms:.2f}ms, exceeding 300ms SLA!"
