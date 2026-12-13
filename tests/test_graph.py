"""Tests for app.graph.* and app.utils.helpers."""

from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import MagicMock, patch, call

from app.models.entity import Entity
from app.models.relationship import Relationship
from app.graph.graph_builder import GraphBuilder
from app.utils.helpers import make_entity_id, truncate, clamp


# ---------------------------------------------------------------------------
# app.utils.helpers tests
# ---------------------------------------------------------------------------

class TestMakeEntityId:
    def test_returns_12_chars(self):
        eid = make_entity_id("GraphRAG", "AI Research Paper")
        assert len(eid) == 12

    def test_deterministic(self):
        assert make_entity_id("GraphRAG", "doc") == make_entity_id("GraphRAG", "doc")

    def test_different_inputs_differ(self):
        assert make_entity_id("GraphRAG", "doc1") != make_entity_id("Acme Corp", "doc1")

    def test_lowercase_hex(self):
        eid = make_entity_id("Test", "doc")
        assert eid == eid.lower()
        assert all(c in "0123456789abcdef" for c in eid)


class TestTruncate:
    def test_short_string_unchanged(self):
        assert truncate("hello", max_chars=100) == "hello"

    def test_long_string_truncated(self):
        result = truncate("a" * 300, max_chars=200)
        assert len(result) == 203  # 200 + "..."

    def test_custom_suffix(self):
        result = truncate("hello world", max_chars=5, suffix="…")
        assert result == "hello…"

    def test_exact_length_not_truncated(self):
        text = "x" * 200
        assert truncate(text, max_chars=200) == text


class TestClamp:
    def test_value_in_range_unchanged(self):
        assert clamp(0.75) == 0.75

    def test_value_above_hi_clamped(self):
        assert clamp(1.5) == 1.0

    def test_value_below_lo_clamped(self):
        assert clamp(-0.1) == 0.0

    def test_boundary_values(self):
        assert clamp(0.0) == 0.0
        assert clamp(1.0) == 1.0


# ---------------------------------------------------------------------------
# GraphBuilder tests (mocked Neo4j driver)
# ---------------------------------------------------------------------------

def _make_mock_manager():
    """Return a Neo4jManager-like mock with a stubbed driver.session()."""
    mgr = MagicMock()
    session = MagicMock()
    session.__enter__ = MagicMock(return_value=session)
    session.__exit__ = MagicMock(return_value=False)
    mgr.driver.session.return_value = session
    return mgr, session


class TestGraphBuilder:
    def _sample_entity(self) -> Entity:
        return Entity(
            id="abc123",
            name="GraphRAG",
            entity_type="TECHNOLOGY",
            description="A knowledge graph RAG technique",
            source_doc="AI Research Paper",
            source_chunk="GraphRAG is a technique...",
            embedding=[0.1] * 384,
        )

    def _sample_relationship(self) -> Relationship:
        return Relationship(
            source="GraphRAG",
            target="Microsoft Research",
            relation_type="DEVELOPED_BY",
            description="GraphRAG was developed by Microsoft Research",
            source_doc="AI Research Paper",
        )

    def test_add_entity_calls_session_run(self):
        mgr, session = _make_mock_manager()
        builder = GraphBuilder(mgr)
        entity = self._sample_entity()
        builder.add_entity(entity)
        assert session.run.called

    def test_add_entity_passes_embedding(self):
        mgr, session = _make_mock_manager()
        builder = GraphBuilder(mgr)
        entity = self._sample_entity()
        builder.add_entity(entity)
        call_kwargs = session.run.call_args.kwargs
        assert "embedding" in call_kwargs
        assert len(call_kwargs["embedding"]) == 384

    def test_add_entity_none_embedding_passes_empty_list(self):
        mgr, session = _make_mock_manager()
        builder = GraphBuilder(mgr)
        entity = self._sample_entity()
        entity.embedding = None
        builder.add_entity(entity)
        call_kwargs = session.run.call_args.kwargs
        assert call_kwargs["embedding"] == []

    def test_add_relationship_calls_session_run(self):
        mgr, session = _make_mock_manager()
        builder = GraphBuilder(mgr)
        rel = self._sample_relationship()
        builder.add_relationship(rel)
        assert session.run.called

    def test_batch_add_entities(self):
        mgr, session = _make_mock_manager()
        builder = GraphBuilder(mgr)
        entities = [self._sample_entity(), self._sample_entity()]
        entities[1].id = "xyz789"
        builder.add_entities_batch(entities)
        assert session.run.call_count == 2
