"""
tests.test_lazy_graph_builder
=============================
Comprehensive unit test suite for Phase 4 Lazy Knowledge Graph Builder.
Verifies status transitions, failure handling, idempotency, caching, and graceful fallbacks.
"""

import unittest
from unittest.mock import MagicMock, patch
from typing import Dict, List, Optional, Tuple

from app.graph.graph_extraction_service import GraphExtractionService
from app.graph.graph_models import ExtractedSubgraph
from app.graph.graph_pipeline import GraphPipeline
from app.graph.lazy_graph_builder import LazyGraphBuilder
from app.models.retrieval_result import RetrievalResult


class MockLLMProvider:
    def __init__(self, response_json: str = '{"entities": [{"name": "AI", "type": "CONCEPT", "description": "Artificial Intelligence"}], "relationships": []}', fail: bool = False):
        self.response_json = response_json
        self.fail = fail

    def generate(self, query: str, context: str, system_prompt: str) -> str:
        if self.fail:
            raise RuntimeError("Gemini API connection timeout / unavailable.")
        return self.response_json


class MockGraphPipeline(GraphPipeline):
    def __init__(self, statuses: Optional[Dict[str, str]] = None, fail_db: bool = False):
        super().__init__(neo4j_manager=MagicMock())
        self.statuses: Dict[str, str] = statuses or {}
        self.fail_db = fail_db
        self.status_history: List[Tuple[str, str]] = []
        self.upserts: List[ExtractedSubgraph] = []

    def get_chunk_statuses(self, chunk_ids: List[str]) -> Dict[str, str]:
        if self.fail_db:
            raise RuntimeError("Neo4j connection error.")
        return {cid: self.statuses.get(cid, "UNPROCESSED") for cid in chunk_ids}

    def update_chunk_status(self, chunk_ids: List[str], status: str) -> None:
        if self.fail_db:
            return
        for cid in chunk_ids:
            self.statuses[cid] = status
            self.status_history.append((cid, status))

    def upsert_subgraph(self, subgraph: ExtractedSubgraph) -> Tuple[int, int]:
        if self.fail_db:
            return 0, 0
        self.upserts.append(subgraph)
        return len(subgraph.entities), len(subgraph.relationships)


class TestLazyGraphBuilder(unittest.TestCase):

    def setUp(self):
        self.chunk1 = RetrievalResult(
            entity="chunk_doc1_0",
            description="DeepMind develops agentic AI architectures.",
            source_doc="doc1.pdf",
            source_chunk="DeepMind develops agentic AI architectures.",
            entity_type="CHUNK",
            score=0.92,
            retriever_name="vector"
        )
        self.chunk2 = RetrievalResult(
            entity="chunk_doc1_1",
            description="Reciprocal rank fusion merges candidate lists.",
            source_doc="doc1.pdf",
            source_chunk="Reciprocal rank fusion merges candidate lists.",
            entity_type="CHUNK",
            score=0.88,
            retriever_name="bm25"
        )

    def test_graph_status_transitions(self):
        """Verify status transitions UNPROCESSED -> PROCESSING -> PROCESSED."""
        provider = MockLLMProvider('{"entities": [{"name": "DeepMind", "type": "ORG", "description": "AI Lab"}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "UNPROCESSED"})
        builder = LazyGraphBuilder(extractor=extractor, pipeline=pipeline)

        trace = []
        res = builder.ensure_graph_for_chunks([self.chunk1], trace=trace)

        self.assertEqual(res.chunks_checked, 1)
        self.assertEqual(res.extracted, 1)
        self.assertEqual(res.already_processed, 0)
        self.assertEqual(pipeline.statuses["chunk_doc1_0"], "PROCESSED")
        # Verify transition sequence recorded
        self.assertIn(("chunk_doc1_0", "PROCESSING"), pipeline.status_history)
        self.assertIn(("chunk_doc1_0", "PROCESSED"), pipeline.status_history)

    def test_failed_retry_and_graceful_handling(self):
        """Verify FAILED status when extraction throws, and ensure retrieval continues."""
        provider = MockLLMProvider(fail=True)
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "UNPROCESSED"})
        builder = LazyGraphBuilder(extractor=extractor, pipeline=pipeline)

        res = builder.ensure_graph_for_chunks([self.chunk1])
        self.assertEqual(res.chunks_checked, 1)
        self.assertEqual(res.extracted, 0)
        self.assertEqual(pipeline.statuses["chunk_doc1_0"], "FAILED")

    def test_merge_creates_no_duplicates_idempotency(self):
        """Verify MERGE upsert pipeline is called exactly once per extracted subgraph."""
        provider = MockLLMProvider('{"entities": [{"name": "DeepMind", "type": "ORG", "description": "AI Lab"}], "relationships": [{"source": "DeepMind", "target": "AI Lab", "type": "IS_A", "description": "Identity"}]}')
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "UNPROCESSED"})
        builder = LazyGraphBuilder(extractor=extractor, pipeline=pipeline)

        res = builder.ensure_graph_for_chunks([self.chunk1])
        self.assertEqual(res.entities_added, 1)
        self.assertEqual(res.relationships_added, 1)
        self.assertEqual(len(pipeline.upserts), 1)

    def test_repeated_queries_do_not_rebuild_graph(self):
        """Verify already processed chunks skip extraction entirely on subsequent queries."""
        pipeline = MockGraphPipeline({"chunk_doc1_0": "PROCESSED", "chunk_doc1_1": "PROCESSED"})
        extractor = MagicMock()
        builder = LazyGraphBuilder(extractor=extractor, pipeline=pipeline)

        res = builder.ensure_graph_for_chunks([self.chunk1, self.chunk2])
        self.assertEqual(res.chunks_checked, 2)
        self.assertEqual(res.already_processed, 2)
        self.assertEqual(res.extracted, 0)
        # Verify extractor was NEVER called
        extractor.extract_from_chunk.assert_not_called()

    def test_chunk_to_entity_links_schema(self):
        """Verify ExtractedSubgraph preserves exact chunk_id for (DocumentChunk)-[:EXTRACTED_TO]->(Entity)."""
        provider = MockLLMProvider('{"entities": [{"name": "Neo4j", "type": "TECH", "description": "Graph DB"}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        sg = extractor.extract_from_chunk("chunk_123", "Neo4j is a graph database.", "db.pdf")
        self.assertEqual(sg.chunk_id, "chunk_123")
        self.assertEqual(sg.entities[0].chunk_id, "chunk_123")

    def test_gemini_unavailable_retrieval_succeeds(self):
        """Verify Gemini unavailable does not raise exception out of LazyGraphBuilder."""
        extractor = GraphExtractionService(llm_provider=MockLLMProvider(fail=True))
        builder = LazyGraphBuilder(extractor=extractor, pipeline=MockGraphPipeline())
        trace = []
        try:
            res = builder.ensure_graph_for_chunks([self.chunk1], trace=trace)
            self.assertEqual(res.extracted, 0)
        except Exception:
            self.fail("LazyGraphBuilder raised exception when LLM provider failed!")

    def test_neo4j_unavailable_system_falls_back_gracefully(self):
        """Verify Neo4j unavailable does not crash LazyGraphBuilder."""
        pipeline = MockGraphPipeline(fail_db=True)
        builder = LazyGraphBuilder(pipeline=pipeline)
        trace = []
        try:
            res = builder.ensure_graph_for_chunks([self.chunk1], trace=trace)
            self.assertEqual(res.chunks_checked, 1)
        except Exception:
            self.fail("LazyGraphBuilder raised exception when Neo4j was unavailable!")

    def test_graph_retriever_returns_connected_entities(self):
        """Verify GraphRetriever returns connected entities from seeds up to hop limit."""
        from app.retrieval.graph_retriever import GraphRetriever
        mock_queries = MagicMock()
        mock_queries.find_related_entities.return_value = [
            {"name": "AI Lab", "description": "Research Lab", "source": "doc1.pdf", "chunk": "chunk_1", "path_descriptions": ["IS_A"]}
        ]
        retriever = GraphRetriever(queries=mock_queries, hop_limit=2)
        res = retriever.search_from_seeds(["DeepMind"], hops=2)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0].entity, "AI Lab")
        self.assertEqual(res[0].hop_distance, 1)

    def test_graph_enrichment_service_orchestration(self):
        """Verify GraphEnrichmentService orchestration and trace formatting."""
        from app.graph.graph_enrichment_service import GraphEnrichmentService
        provider = MockLLMProvider('{"entities": [{"name": "Gemini", "type": "AI", "description": "LLM", "confidence": 0.95}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "UNPROCESSED"})
        service = GraphEnrichmentService(extractor=extractor, pipeline=pipeline)

        trace = []
        res = service.enrich_chunks([self.chunk1], trace=trace)
        self.assertEqual(res.candidate_chunks, 1)
        self.assertEqual(res.extracted_chunks, 1)
        self.assertIn("Graph Enrichment", trace[0])
        self.assertEqual(res.status_distribution.get("UNPROCESSED"), 1)

    def test_stale_lifecycle_reprocessing(self):
        """Verify chunks with status STALE are picked up for re-extraction."""
        from app.graph.graph_enrichment_service import GraphEnrichmentService
        provider = MockLLMProvider('{"entities": [{"name": "DeepMind", "type": "ORG", "description": "Lab", "confidence": 0.9}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "STALE"})
        service = GraphEnrichmentService(extractor=extractor, pipeline=pipeline)

        res = service.enrich_chunks([self.chunk1])
        self.assertEqual(res.stale_reprocessed, 1)
        self.assertEqual(res.extracted_chunks, 1)

    def test_confidence_filtering(self):
        """Verify entities and relationships below confidence threshold are discarded."""
        from app.graph.graph_enrichment_service import GraphEnrichmentService
        # Return entity below 0.75 threshold
        provider = MockLLMProvider('{"entities": [{"name": "LowConf", "type": "CONCEPT", "description": "Uncertain", "confidence": 0.40}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        pipeline = MockGraphPipeline({"chunk_doc1_0": "UNPROCESSED"})
        service = GraphEnrichmentService(extractor=extractor, pipeline=pipeline)

        res = service.enrich_chunks([self.chunk1])
        self.assertEqual(res.discarded_low_confidence, 1)
        self.assertEqual(res.entities_added, 0)

    def test_batch_extraction(self):
        """Verify extract_batch generates subgraphs across multiple candidate chunks."""
        provider = MockLLMProvider('{"entities": [{"name": "AI", "type": "TECH", "description": "Tech", "chunk_id": "chunk_doc1_0", "confidence": 0.9}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        subgraphs = extractor.extract_batch([self.chunk1, self.chunk2])
        self.assertEqual(len(subgraphs), 2)
        self.assertEqual(subgraphs[0].status, "PROCESSED")

    def test_graph_version_and_provenance_fields(self):
        """Verify ExtractedEntity contains provenance and graph_version fields."""
        provider = MockLLMProvider('{"entities": [{"name": "Entity1", "type": "TYPE", "description": "Desc", "confidence": 0.85}], "relationships": []}')
        extractor = GraphExtractionService(llm_provider=provider)
        sub = extractor.extract_from_chunk("chunk_1", "Content text", "doc.pdf", page_number=5)
        ent = sub.entities[0]
        self.assertEqual(ent.confidence, 0.85)
        self.assertEqual(ent.source_doc, "doc.pdf")
        self.assertEqual(ent.page_number, 5)
        self.assertEqual(ent.graph_version, 1)
        self.assertTrue(ent.created_at)

    def test_entity_only_traversal_cypher(self):
        """Verify GraphQueries.find_related_entities enforces entity-only traversal in Cypher."""
        from app.graph.graph_queries import GraphQueries
        queries = GraphQueries(manager=MagicMock())
        # Verify get_chunk_statuses or find_related_entities doesn't use start:DocumentChunk
        import inspect
        source = inspect.getsource(queries.find_related_entities)
        self.assertIn("start:Entity", source)
        self.assertNotIn("start:DocumentChunk", source)


if __name__ == "__main__":
    unittest.main()
