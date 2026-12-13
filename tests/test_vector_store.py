"""
tests.test_vector_store
=======================
Comprehensive unit tests for the Enterprise GraphRAG Vector Storage Foundation (Phase 1).
Tests abstract interface compliance, InMemory store operations, Neo4j vector operations, and Factory instantiation.
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from app.retrieval.stores.base import VectorStore
from app.retrieval.stores.in_memory_store import InMemoryVectorStore
from app.retrieval.stores.neo4j_store import Neo4jVectorStore
from app.retrieval.stores.factory import VectorStoreFactory


class TestVectorStoreInterface(unittest.TestCase):
    """Verify abstract base class enforcement and contract signatures."""

    def test_cannot_instantiate_abstract_class(self):
        """VectorStore cannot be instantiated directly."""
        with self.assertRaises(TypeError):
            VectorStore()  # type: ignore[abstract]

    def test_abstract_methods_present(self):
        """All required methods must be defined as abstract methods."""
        abstract_methods = VectorStore.__abstractmethods__
        expected = {"setup_index", "insert_chunks", "delete_chunks", "search_by_embedding", "health_check"}
        self.assertEqual(expected, abstract_methods)


class TestInMemoryVectorStore(unittest.TestCase):
    """Verify thread-safe in-memory vector store operations."""

    def setUp(self):
        self.store = InMemoryVectorStore()

    def test_setup_index_and_health_check(self):
        self.assertTrue(self.store.setup_index())
        self.assertTrue(self.store.health_check())

    def test_insert_search_and_delete(self):
        chunks = [
            {
                "chunk_id": "chunk_1",
                "embedding": [1.0, 0.0, 0.0],
                "content": "First chunk passage",
                "source_name": "doc1.pdf",
            },
            {
                "chunk_id": "chunk_2",
                "embedding": [0.0, 1.0, 0.0],
                "content": "Second chunk passage",
                "source_name": "doc2.pdf",
            },
        ]

        # Insert
        count = self.store.insert_chunks(chunks)
        self.assertEqual(count, 2)

        # Search matching chunk_1
        results = self.store.search_by_embedding([1.0, 0.0, 0.0], top_k=5)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["chunk_id"], "chunk_1")
        self.assertAlmostEqual(results[0]["score"], 1.0, places=4)
        self.assertEqual(results[0]["source_name"], "doc1.pdf")

        # Search with filter
        filtered = self.store.search_by_embedding(
            [1.0, 0.0, 0.0], top_k=5, filters={"source_name": "doc2.pdf"}
        )
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["chunk_id"], "chunk_2")

        # Delete chunk_1
        deleted = self.store.delete_chunks(["chunk_1"])
        self.assertEqual(deleted, 1)

        remaining = self.store.search_by_embedding([1.0, 0.0, 0.0], top_k=5)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["chunk_id"], "chunk_2")


class TestNeo4jVectorStore(unittest.TestCase):
    """Verify Neo4jVectorStore queries chunk_embedding_index exclusively using driver mock."""

    def setUp(self):
        self.mock_driver = MagicMock()
        self.mock_session = MagicMock()
        self.mock_driver.session.return_value.__enter__.return_value = self.mock_session
        self.store = Neo4jVectorStore(
            driver=self.mock_driver,
            index_name="test_chunk_index",
            dimension=384,
        )

    def test_setup_index(self):
        success = self.store.setup_index()
        self.assertTrue(success)
        self.mock_session.run.assert_called_once()
        query = self.mock_session.run.call_args[0][0]
        self.assertIn("CREATE VECTOR INDEX test_chunk_index IF NOT EXISTS", query)
        self.assertIn("FOR (c:DocumentChunk) ON (c.embedding)", query)
        self.assertNotIn("Entity", query)

    def test_health_check(self):
        self.assertTrue(self.store.health_check())
        self.mock_driver.verify_connectivity.assert_called_once()

    def test_insert_chunks(self):
        chunks = [
            {"chunk_id": "c_100", "embedding": [0.1] * 384, "content": "Sample"},
        ]
        count = self.store.insert_chunks(chunks)
        self.assertEqual(count, 1)
        self.mock_session.run.assert_called_once()
        query = self.mock_session.run.call_args[0][0]
        self.assertIn("MERGE (c:DocumentChunk {chunk_id: $chunk_id})", query)

    def test_delete_chunks(self):
        mock_result = MagicMock()
        mock_result.single.return_value = {"deleted_count": 2}
        self.mock_session.run.return_value = mock_result

        deleted = self.store.delete_chunks(["c_100", "c_101"])
        self.assertEqual(deleted, 2)
        query = self.mock_session.run.call_args[0][0]
        self.assertIn("MATCH (c:DocumentChunk)", query)
        self.assertIn("DELETE c", query)

    def test_search_by_embedding(self):
        mock_node = MagicMock()
        mock_node.element_id = "c_100"
        mock_node.__iter__.return_value = iter([("chunk_id", "c_100"), ("content", "Chunk text")])
        mock_node.get.side_effect = lambda k, d=None: {"chunk_id": "c_100", "content": "Chunk text"}.get(k, d)

        mock_record = {"node": {"chunk_id": "c_100", "content": "Chunk text"}, "score": 0.95}
        self.mock_session.run.return_value = [mock_record]

        results = self.store.search_by_embedding([0.1] * 384, top_k=5)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["chunk_id"], "c_100")
        self.assertEqual(results[0]["score"], 0.95)
        query = self.mock_session.run.call_args[0][0]
        self.assertIn("CALL db.index.vector.queryNodes($index_name, $search_k, $query_vector)", query)


class TestVectorStoreFactory(unittest.TestCase):
    """Verify configuration-driven instantiation from VectorStoreFactory."""

    def test_factory_in_memory(self):
        store = VectorStoreFactory.get_store("in_memory")
        self.assertIsInstance(store, InMemoryVectorStore)

    def test_factory_neo4j(self):
        mock_driver = MagicMock()
        store = VectorStoreFactory.get_store("neo4j", driver=mock_driver)
        self.assertIsInstance(store, Neo4jVectorStore)

    def test_factory_qdrant_unsupported(self):
        with self.assertRaises(NotImplementedError):
            VectorStoreFactory.get_store("qdrant")

    def test_factory_fallback(self):
        store = VectorStoreFactory.get_store("unknown_backend")
        self.assertIsInstance(store, InMemoryVectorStore)


if __name__ == "__main__":
    unittest.main()
