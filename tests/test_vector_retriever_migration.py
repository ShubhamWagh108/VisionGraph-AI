"""
tests.test_vector_retriever_migration
=====================================
Comprehensive unit tests verifying Phase 2 migration of VectorRetriever
to consume the pluggable VectorStore abstraction.
Verifies Dependency Injection, Neo4j & InMemory backends, ranking stability,
metadata preservation, filtering, top-k enforcement, and graceful fallback.
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from app.models.retrieval_result import RetrievalResult
from app.retrieval.vector_retriever import VectorRetriever
from app.retrieval.stores.base import VectorStore
from app.retrieval.stores.in_memory_store import InMemoryVectorStore
from app.retrieval.stores.neo4j_store import Neo4jVectorStore


class TestVectorRetrieverMigration(unittest.TestCase):
    """Verify VectorRetriever migration compliance against Phase 2 requirements."""

    def setUp(self):
        self.in_memory_store = InMemoryVectorStore()
        chunks = [
            {
                "chunk_id": "chunk_doc1_p1",
                "embedding": [1.0, 0.0, 0.0],
                "content": "Professional Experience at Microsoft Research...",
                "source_name": "Resume.pdf",
                "modality": "text",
            },
            {
                "chunk_id": "chunk_doc2_p1",
                "embedding": [0.6, 0.8, 0.0],
                "content": "Microsoft Annual Report FY2025 financial highlights...",
                "source_name": "AnnualReport.pdf",
                "modality": "text",
            },
            {
                "chunk_id": "chunk_doc3_p1",
                "embedding": [0.0, 1.0, 0.0],
                "content": "Unrelated culinary recipes guide...",
                "source_name": "Cookbook.pdf",
                "modality": "text",
            },
        ]
        self.in_memory_store.insert_chunks(chunks)

    def test_dependency_injection(self):
        """VectorRetriever must receive VectorStore through dependency injection."""
        retriever = VectorRetriever(store=self.in_memory_store)
        self.assertIs(retriever._store, self.in_memory_store)

    def test_in_memory_backend_and_ranking(self):
        """Verify InMemory backend returns ordered RetrievalResult objects."""
        retriever = VectorRetriever(store=self.in_memory_store)
        query_vec = [1.0, 0.0, 0.0]
        results = retriever.search_by_embedding(query_vec, top_k=5)

        self.assertEqual(len(results), 3)
        self.assertIsInstance(results[0], RetrievalResult)
        # Ranking check: 1.0 > 0.6 > 0.0
        self.assertEqual(results[0].entity, "chunk_doc1_p1")
        self.assertAlmostEqual(results[0].score, 1.0, places=4)
        self.assertEqual(results[1].entity, "chunk_doc2_p1")
        self.assertAlmostEqual(results[1].score, 0.6, places=4)
        self.assertEqual(results[2].entity, "chunk_doc3_p1")
        self.assertAlmostEqual(results[2].score, 0.0, places=4)

    def test_retrieval_result_compatibility_and_metadata(self):
        """Verify returned objects conform strictly to RetrievalResult schema."""
        retriever = VectorRetriever(store=self.in_memory_store)
        results = retriever.search_by_embedding([1.0, 0.0, 0.0], top_k=1)
        hit = results[0]

        self.assertEqual(hit.retriever_name, "vector")
        self.assertGreaterEqual(hit.latency_ms, 0.0)
        self.assertEqual(hit.source_doc, "Resume.pdf")
        self.assertIn("Professional Experience", hit.description)
        self.assertIn("Professional Experience", hit.source_chunk)
        self.assertEqual(hit.entity_type, "text")

    def test_filters_unchanged(self):
        """Verify metadata filters continue working as before."""
        retriever = VectorRetriever(store=self.in_memory_store)
        filtered = retriever.search_by_embedding(
            [1.0, 0.0, 0.0], top_k=5, filters={"source_name": "AnnualReport.pdf"}
        )
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].entity, "chunk_doc2_p1")

    def test_top_k_unchanged(self):
        """Verify top_k parameter bounds result count."""
        retriever = VectorRetriever(store=self.in_memory_store)
        results = retriever.search_by_embedding([1.0, 0.0, 0.0], top_k=2)
        self.assertEqual(len(results), 2)

    def test_neo4j_backend_via_mock(self):
        """Verify VectorRetriever works cleanly when backed by Neo4jVectorStore."""
        mock_neo4j_store = MagicMock(spec=Neo4jVectorStore)
        mock_neo4j_store.search_by_embedding.return_value = [
            {
                "chunk_id": "neo4j_chunk_1",
                "content": "GraphRAG entity traversal...",
                "source_name": "Research.pdf",
                "modality": "text",
                "score": 0.96,
            }
        ]
        retriever = VectorRetriever(store=mock_neo4j_store)
        results = retriever.search_by_embedding([0.1] * 384, top_k=10)

        mock_neo4j_store.search_by_embedding.assert_called_once_with([0.1] * 384, top_k=10, filters=None)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].entity, "neo4j_chunk_1")
        self.assertEqual(results[0].score, 0.96)

    def test_factory_initialization_and_backward_compat(self):
        """Verify legacy positional argument initializes store via VectorStoreFactory."""
        mock_queries = MagicMock()
        mock_queries._mgr.driver = MagicMock()

        retriever = VectorRetriever(mock_queries)
        self.assertIsNotNone(retriever._store)

    def test_graceful_fallback_on_failure(self):
        """Verify VectorRetriever falls back gracefully without crashing if store fails."""
        failing_store = MagicMock(spec=VectorStore)
        failing_store.search_by_embedding.side_effect = RuntimeError("Neo4j database down!")

        retriever = VectorRetriever(store=failing_store)
        with patch("app.retrieval.vector_retriever.VectorStoreFactory.get_store") as mock_get_store:
            mock_fallback = MagicMock(spec=VectorStore)
            mock_fallback.search_by_embedding.return_value = [
                {"chunk_id": "fb_1", "content": "Fallback content", "score": 0.88}
            ]
            mock_get_store.return_value = mock_fallback

            results = retriever.search_by_embedding([0.1] * 384, top_k=5)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].entity, "fb_1")
            self.assertAlmostEqual(results[0].score, 0.88, places=4)


if __name__ == "__main__":
    unittest.main()
