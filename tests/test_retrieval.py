"""Tests for app.retrieval — CitationVerifier and RetrievalService utilities."""

from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app.generation.citation_verifier import CitationVerifier
from app.retrieval.retrieval_service import RetrievalService


# ---------------------------------------------------------------------------
# CitationVerifier tests
# ---------------------------------------------------------------------------

class TestCitationVerifier:
    @pytest.fixture
    def verifier(self) -> CitationVerifier:
        return CitationVerifier()

    @pytest.fixture
    def source_map(self) -> dict:
        return {
            "[1]": {
                "document": "AI Research Paper",
                "text": "GraphRAG was developed by Microsoft Research...",
                "entity": "GraphRAG",
                "similarity_score": 0.91,
            },
            "[2]": {
                "document": "Company Report",
                "text": "Acme Corp was founded in 2020...",
                "entity": "Acme Corp",
                "similarity_score": 0.78,
            },
        }

    def test_extracts_single_citation(self, verifier, source_map):
        answer = "GraphRAG was built at Microsoft [1]."
        citations = verifier.verify(answer, source_map)
        assert len(citations) == 1
        assert citations[0].source_document == "AI Research Paper"

    def test_extracts_multiple_citations(self, verifier, source_map):
        answer = "GraphRAG [1] and Acme Corp [2] are related."
        citations = verifier.verify(answer, source_map)
        assert len(citations) == 2

    def test_deduplicates_repeated_refs(self, verifier, source_map):
        answer = "As stated [1], this is confirmed [1] again."
        citations = verifier.verify(answer, source_map)
        assert len(citations) == 1

    def test_missing_ref_silently_skipped(self, verifier, source_map):
        answer = "Some claim [99]."
        citations = verifier.verify(answer, source_map)
        assert len(citations) == 0

    def test_confidence_matches_similarity_score(self, verifier, source_map):
        answer = "GraphRAG [1]."
        citations = verifier.verify(answer, source_map)
        assert abs(citations[0].confidence - 0.91) < 1e-6

    def test_confidence_clamped_to_one(self, verifier):
        """Scores slightly above 1.0 (floating-point rounding) must be clamped."""
        sm = {"[1]": {"document": "d", "text": "t", "entity": "e", "similarity_score": 1.001}}
        citations = verifier.verify("claim [1].", sm)
        assert citations[0].confidence <= 1.0

    def test_no_citations_in_answer(self, verifier, source_map):
        answer = "There are no citations in this answer."
        citations = verifier.verify(answer, source_map)
        assert citations == []


# ---------------------------------------------------------------------------
# RetrievalService.build_context_text tests (static method, no Neo4j needed)
# ---------------------------------------------------------------------------

class TestBuildContextText:
    def _make_source_map(self) -> dict:
        return {
            "[1]": {"entity": "GraphRAG", "description": "A MS Research technique", "document": "doc1", "text": "...", "similarity_score": 0.9},
            "[2]": {"entity": "Darren Edge", "description": "Researcher at MS", "document": "doc1", "text": "...", "similarity_score": 0.85},
        }

    def test_contains_all_entities(self):
        sm = self._make_source_map()
        ctx = RetrievalService.build_context_text(sm)
        assert "GraphRAG" in ctx
        assert "Darren Edge" in ctx

    def test_keys_appear_in_output(self):
        sm = self._make_source_map()
        ctx = RetrievalService.build_context_text(sm)
        assert "[1]" in ctx
        assert "[2]" in ctx

    def test_empty_source_map_returns_empty_string(self):
        assert RetrievalService.build_context_text({}) == ""
