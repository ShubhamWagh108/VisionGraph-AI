"""Tests for app.embeddings.embedder."""

from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app.embeddings.embedder import Embedder, EMBEDDING_DIM


@pytest.fixture(scope="module")
def embedder() -> Embedder:
    """Shared Embedder instance — model loaded once per test session."""
    return Embedder()


class TestEmbedText:
    def test_returns_correct_dimension(self, embedder: Embedder):
        vec = embedder.embed_text("GraphRAG was developed by Microsoft Research")
        assert len(vec) == EMBEDDING_DIM

    def test_empty_string_returns_zero_vector(self, embedder: Embedder):
        vec = embedder.embed_text("")
        assert len(vec) == EMBEDDING_DIM
        assert all(v == 0.0 for v in vec)

    def test_whitespace_returns_zero_vector(self, embedder: Embedder):
        vec = embedder.embed_text("   ")
        assert all(v == 0.0 for v in vec)

    def test_cosine_normalised(self, embedder: Embedder):
        import math
        vec = embedder.embed_text("hello world")
        norm = math.sqrt(sum(v * v for v in vec))
        assert abs(norm - 1.0) < 1e-4, f"Expected unit norm, got {norm:.6f}"

    def test_different_texts_differ(self, embedder: Embedder):
        v1 = embedder.embed_text("Acme Corp was founded in San Francisco")
        v2 = embedder.embed_text("GraphRAG uses knowledge graphs")
        assert v1 != v2

    def test_same_text_is_deterministic(self, embedder: Embedder):
        text = "Reproducibility check"
        assert embedder.embed_text(text) == embedder.embed_text(text)


class TestEmbedBatch:
    def test_batch_length_matches_input(self, embedder: Embedder):
        texts = ["alpha", "beta", "gamma"]
        vecs = embedder.embed_batch(texts)
        assert len(vecs) == len(texts)

    def test_each_vector_correct_dim(self, embedder: Embedder):
        vecs = embedder.embed_batch(["one", "two"])
        for v in vecs:
            assert len(v) == EMBEDDING_DIM

    def test_empty_list_returns_empty(self, embedder: Embedder):
        assert embedder.embed_batch([]) == []

    def test_semantic_similarity(self, embedder: Embedder):
        """Semantically similar texts should score higher than dissimilar ones."""
        import math

        def dot(a, b):
            return sum(x * y for x, y in zip(a, b))

        texts = [
            "Microsoft Research developed GraphRAG",
            "GraphRAG is a Microsoft Research project",
            "Acme Corp makes business analytics software",
        ]
        v1, v2, v3 = embedder.embed_batch(texts)
        sim_same = dot(v1, v2)
        sim_diff = dot(v1, v3)
        assert sim_same > sim_diff, (
            f"Expected similar texts to score higher: {sim_same:.4f} vs {sim_diff:.4f}"
        )


class TestEntityText:
    def test_combines_name_and_description(self):
        result = Embedder.entity_text("GraphRAG", "A knowledge graph RAG technique")
        assert "GraphRAG" in result
        assert "knowledge graph" in result

    def test_empty_description_uses_name_only(self):
        result = Embedder.entity_text("GraphRAG", "")
        assert result == "GraphRAG"

    def test_both_empty_returns_empty_string(self):
        result = Embedder.entity_text("", "")
        assert result == ""
