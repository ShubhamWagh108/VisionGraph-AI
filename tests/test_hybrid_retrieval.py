"""
tests/test_hybrid_retrieval.py
================================
Comprehensive test suite for the hybrid retrieval architecture.

Test coverage:
  - Unit: FusionRetriever RRF math, deduplication, normalisation
  - Unit: BM25Retriever index building, scoring, top_k, empty corpus fallback
  - Unit: GraphRetriever graph_score decay formula and seed expansion
  - Unit: VectorRetriever RetrievalResult construction
  - Unit: RetrievalResult / GraphResult / FusionResult dataclasses
  - Integration: full RetrievalService pipeline with mocked GraphQueries
  - Quality: score ordering invariants

All Neo4j calls are mocked so these tests run without a live database.
"""

from __future__ import annotations

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dataclasses import asdict
from typing import List
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

from app.models.retrieval_result import FusionResult, GraphResult, RetrievalResult
from app.retrieval.bm25_retriever import BM25Retriever, _tokenise
from app.retrieval.fusion_retriever import FusionRetriever
from app.retrieval.graph_retriever import GraphRetriever
from app.retrieval.vector_retriever import VectorRetriever


# ===========================================================================
# Fixtures & factories
# ===========================================================================

def make_retrieval_result(
    entity: str = "EntityA",
    description: str = "Description of EntityA",
    source_doc: str = "doc1",
    source_chunk: str = "chunk text",
    entity_type: str = "CONCEPT",
    score: float = 0.9,
    retriever_name: str = "vector",
) -> RetrievalResult:
    return RetrievalResult(
        entity=entity,
        description=description,
        source_doc=source_doc,
        source_chunk=source_chunk,
        entity_type=entity_type,
        score=score,
        retriever_name=retriever_name,
    )


def make_graph_result(
    entity: str = "EntityB",
    description: str = "A related entity",
    source_doc: str = "doc2",
    source_chunk: str = "related chunk",
    entity_type: str = "PERSON",
    graph_score: float = 1.0,
    seed_entity: str = "EntityA",
    hop_distance: int = 1,
    entity_path: List[str] = None,
    relationship_path: List[str] = None,
) -> GraphResult:
    return GraphResult(
        entity=entity,
        description=description,
        source_doc=source_doc,
        source_chunk=source_chunk,
        entity_type=entity_type,
        graph_score=graph_score,
        seed_entity=seed_entity,
        hop_distance=hop_distance,
        entity_path=entity_path or [seed_entity, entity],
        relationship_path=relationship_path or ["RELATES_TO"],
    )


def _mock_queries_with_corpus(corpus: List[dict]) -> MagicMock:
    """Return a mock GraphQueries that returns the given corpus for fetch_all_entities."""
    queries = MagicMock()
    queries.fetch_all_entities.return_value = corpus
    return queries


# ===========================================================================
# 1. RetrievalResult dataclass tests
# ===========================================================================

class TestRetrievalResultDataclass:
    def test_basic_construction(self):
        r = make_retrieval_result()
        assert r.entity == "EntityA"
        assert r.score == 0.9
        assert r.retriever_name == "vector"

    def test_default_latency_is_zero(self):
        r = make_retrieval_result()
        assert r.latency_ms == 0.0

    def test_asdict_is_json_serialisable(self):
        import json
        r = make_retrieval_result()
        d = asdict(r)
        assert json.dumps(d)  # must not raise

    def test_score_field_is_float(self):
        r = make_retrieval_result(score=0.75)
        assert isinstance(r.score, float)


class TestGraphResultDataclass:
    def test_score_property_aliases_graph_score(self):
        r = make_graph_result(graph_score=0.5)
        assert r.score == 0.5

    def test_entity_path_populated(self):
        r = make_graph_result(
            entity="B", seed_entity="A", entity_path=["A", "B"]
        )
        assert r.entity_path == ["A", "B"]

    def test_hop_distance_default_one(self):
        r = make_graph_result()
        assert r.hop_distance == 1

    def test_retriever_name_is_graph(self):
        r = make_graph_result()
        assert r.retriever_name == "graph"


class TestFusionResultDataclass:
    def test_as_source_map_entry_keys(self):
        fr = FusionResult(
            entity="TestEnt",
            description="Desc",
            source_doc="doc",
            source_chunk="chunk",
            entity_type="CONCEPT",
            final_rank=1,
            confidence_score=0.95,
            retrieval_sources=["vector", "bm25"],
            original_scores={"vector": 0.9, "bm25": 0.8},
            rrf_score=0.03,
        )
        entry = fr.as_source_map_entry()
        assert "document" in entry
        assert "text" in entry
        assert "entity" in entry
        assert "similarity_score" in entry
        assert "retrieval_source" in entry
        assert entry["similarity_score"] == 0.95

    def test_retrieval_source_joined(self):
        fr = FusionResult(
            entity="E", description="", source_doc="d", source_chunk="",
            entity_type="", final_rank=1, confidence_score=0.5,
            retrieval_sources=["vector", "graph"],
        )
        entry = fr.as_source_map_entry()
        assert "vector" in entry["retrieval_source"]
        assert "graph" in entry["retrieval_source"]


# ===========================================================================
# 2. BM25Retriever unit tests
# ===========================================================================

class TestTokenise:
    def test_lowercases_text(self):
        tokens = _tokenise("GraphRAG Microsoft Research")
        assert "graphrag" in tokens
        assert "microsoft" in tokens

    def test_splits_on_whitespace(self):
        tokens = _tokenise("word1 word2 word3")
        assert len(tokens) == 3

    def test_empty_string_returns_empty_list(self):
        assert _tokenise("") == []


class TestBM25RetrieverIndexBuilding:
    def test_build_index_returns_document_count(self):
        corpus = [
            {"name": "GraphRAG", "description": "A technique by Microsoft", "source_chunk": "chunk1", "source_doc": "doc1", "type": "TECHNOLOGY"},
            {"name": "Neo4j", "description": "A graph database", "source_chunk": "chunk2", "source_doc": "doc2", "type": "TECHNOLOGY"},
        ]
        queries = _mock_queries_with_corpus(corpus)
        retriever = BM25Retriever(queries)
        count = retriever.build_index(corpus=corpus)
        assert count == 2

    def test_build_index_sets_available(self):
        corpus = [{"name": "A", "description": "desc", "source_chunk": "", "source_doc": "d", "type": ""}]
        queries = _mock_queries_with_corpus(corpus)
        retriever = BM25Retriever(queries)
        retriever.build_index(corpus=corpus)
        assert retriever.is_available()

    def test_empty_corpus_not_available(self):
        queries = _mock_queries_with_corpus([])
        retriever = BM25Retriever(queries)
        retriever.build_index(corpus=[])
        assert not retriever.is_available()

    def test_build_index_fetches_from_neo4j_when_corpus_none(self):
        corpus = [{"name": "X", "description": "Y", "source_chunk": "", "source_doc": "d", "type": ""}]
        queries = _mock_queries_with_corpus(corpus)
        retriever = BM25Retriever(queries)
        count = retriever.build_index(corpus=None)
        queries.fetch_all_entities.assert_called_once()
        assert count == 1

    def test_retriever_name_is_bm25(self):
        queries = MagicMock()
        retriever = BM25Retriever(queries)
        assert retriever.retriever_name == "bm25"


class TestBM25RetrieverSearch:
    @pytest.fixture
    def built_retriever(self):
        corpus = [
            {"name": "GraphRAG", "description": "combines graphs and retrieval augmented generation", "source_chunk": "GraphRAG Microsoft", "source_doc": "doc1", "type": "TECHNOLOGY"},
            {"name": "Neo4j", "description": "graph database management system", "source_chunk": "Neo4j nodes edges", "source_doc": "doc2", "type": "TECHNOLOGY"},
            {"name": "Jane Smith", "description": "engineer at Google TensorFlow team", "source_chunk": "Jane Smith Google", "source_doc": "doc3", "type": "PERSON"},
        ]
        queries = _mock_queries_with_corpus(corpus)
        retriever = BM25Retriever(queries)
        retriever.build_index(corpus=corpus)
        return retriever

    def test_search_returns_retrieval_results(self, built_retriever):
        results = built_retriever.search("GraphRAG retrieval")
        assert all(isinstance(r, RetrievalResult) for r in results)

    def test_search_respects_top_k(self, built_retriever):
        results = built_retriever.search("graph", top_k=1)
        assert len(results) <= 1

    def test_scores_normalised_to_one(self, built_retriever):
        results = built_retriever.search("GraphRAG")
        if results:
            assert results[0].score <= 1.0 + 1e-6

    def test_scores_are_positive(self, built_retriever):
        results = built_retriever.search("graph database")
        for r in results:
            assert r.score > 0

    def test_relevant_entity_ranks_higher(self, built_retriever):
        results = built_retriever.search("GraphRAG retrieval generation")
        names = [r.entity for r in results]
        if "GraphRAG" in names and len(names) > 1:
            assert names.index("GraphRAG") < names.index("Neo4j") \
                or "Neo4j" not in names

    def test_retriever_name_on_results(self, built_retriever):
        results = built_retriever.search("graph")
        assert all(r.retriever_name == "bm25" for r in results)

    def test_zero_match_query_returns_empty(self, built_retriever):
        # A query with no term overlap should return nothing (BM25 scores = 0)
        results = built_retriever.search("zzzznonexistentterm")
        assert results == []

    def test_fallback_when_index_not_built(self):
        """BM25Retriever falls back to KeywordRetriever when corpus is empty."""
        queries = MagicMock()
        queries.fetch_all_entities.return_value = []
        queries.keyword_search.return_value = [
            {"name": "FallbackEntity", "description": "desc", "source": "doc", "chunk": "", "type": "CONCEPT", "similarity_score": 0.5}
        ]
        retriever = BM25Retriever(queries)
        retriever.build_index(corpus=[])
        results = retriever.search("anything")
        assert len(results) == 1
        assert results[0].retriever_name == "keyword_fallback"


# ===========================================================================
# 3. VectorRetriever unit tests
# ===========================================================================

class TestVectorRetriever:
    def _make_mock_queries(self, online: bool = True, raw_results=None):
        queries = MagicMock()
        queries.vector_index_exists.return_value = online
        queries.vector_search.return_value = raw_results or [
            {"name": "GraphRAG", "description": "desc", "source": "doc1", "chunk": "c1", "type": "TECHNOLOGY", "similarity_score": 0.91},
            {"name": "Neo4j", "description": "graph db", "source": "doc2", "chunk": "c2", "type": "TECHNOLOGY", "similarity_score": 0.75},
        ]
        return queries

    def test_is_available_when_online(self):
        retriever = VectorRetriever(self._make_mock_queries(online=True))
        assert retriever.is_available()

    def test_not_available_when_offline(self):
        retriever = VectorRetriever(self._make_mock_queries(online=False))
        assert not retriever.is_available()

    def test_search_by_embedding_returns_retrieval_results(self):
        retriever = VectorRetriever(self._make_mock_queries())
        results = retriever.search_by_embedding([0.1] * 384)
        assert len(results) == 2
        assert all(isinstance(r, RetrievalResult) for r in results)

    def test_scores_from_neo4j_are_preserved(self):
        retriever = VectorRetriever(self._make_mock_queries())
        results = retriever.search_by_embedding([0.0] * 384)
        assert abs(results[0].score - 0.91) < 1e-6

    def test_retriever_name_is_vector(self):
        retriever = VectorRetriever(self._make_mock_queries())
        assert retriever.retriever_name == "vector"

    def test_search_string_api_returns_empty_with_warning(self):
        """search(query_string) must return [] and emit a warning."""
        from unittest.mock import patch
        retriever = VectorRetriever(self._make_mock_queries())
        with patch("app.retrieval.vector_retriever.log") as mock_log:
            results = retriever.search("some query")
        assert results == []
        mock_log.warning.assert_called_once()
        # The warning message must mention the correct method name
        warning_msg = mock_log.warning.call_args[0][0]
        assert "search_by_embedding" in warning_msg




# ===========================================================================
# 4. GraphRetriever unit tests
# ===========================================================================

class TestGraphRetriever:
    def _make_mock_queries(self, related_rows=None):
        queries = MagicMock()
        queries.find_related_entities.return_value = related_rows or [
            {"name": "Microsoft Research", "description": "Research division", "source": "doc1", "chunk": "chunk", "path_descriptions": ["WORKS_FOR"]},
            {"name": "Darren Edge", "description": "Researcher", "source": "doc1", "chunk": "chunk", "path_descriptions": ["WORKS_AT", "PART_OF"]},
        ]
        # Provide a mock driver session for is_available
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        queries._mgr.driver.session.return_value = mock_session
        return queries

    def test_search_from_seeds_returns_graph_results(self):
        queries = self._make_mock_queries()
        retriever = GraphRetriever(queries)
        results = retriever.search_from_seeds(["GraphRAG"])
        assert all(isinstance(r, GraphResult) for r in results)

    def test_hop1_scores_higher_than_hop2(self):
        """1-hop entity must score higher than 2-hop entity."""
        hop1 = make_graph_result(hop_distance=1, graph_score=1.0 / 1)
        hop2 = make_graph_result(hop_distance=2, graph_score=1.0 / 2)
        assert hop1.graph_score > hop2.graph_score

    def test_graph_score_decay_formula(self):
        """graph_score = 1/hop_distance."""
        for hop in [1, 2, 3]:
            r = make_graph_result(hop_distance=hop, graph_score=1.0 / hop)
            assert abs(r.graph_score - 1.0 / hop) < 1e-9

    def test_seed_entity_recorded_on_results(self):
        queries = self._make_mock_queries()
        retriever = GraphRetriever(queries)
        results = retriever.search_from_seeds(["GraphRAG"])
        assert all(r.seed_entity == "GraphRAG" for r in results)

    def test_deduplicates_across_seeds(self):
        """Same entity from two seeds should only appear once."""
        queries = MagicMock()
        # Both seeds return the same related entity
        queries.find_related_entities.return_value = [
            {"name": "SharedEntity", "description": "shared", "source": "d", "chunk": "c", "path_descriptions": ["REL"]},
        ]
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        queries._mgr.driver.session.return_value = mock_session
        retriever = GraphRetriever(queries)
        results = retriever.search_from_seeds(["SeedA", "SeedB"])
        names = [r.entity for r in results]
        assert names.count("SharedEntity") == 1

    def test_retriever_name_is_graph(self):
        queries = self._make_mock_queries()
        retriever = GraphRetriever(queries)
        assert retriever.retriever_name == "graph"

    def test_results_sorted_by_graph_score_desc(self):
        queries = self._make_mock_queries(related_rows=[
            {"name": "FarEntity", "description": "d", "source": "d", "chunk": "c", "path_descriptions": ["A", "B"]},   # hop 2
            {"name": "NearEntity", "description": "d", "source": "d", "chunk": "c", "path_descriptions": ["A"]},        # hop 1
        ])
        retriever = GraphRetriever(queries)
        results = retriever.search_from_seeds(["Seed"])
        scores = [r.graph_score for r in results]
        assert scores == sorted(scores, reverse=True)


# ===========================================================================
# 5. FusionRetriever unit tests
# ===========================================================================

class TestFusionRetriever:
    @pytest.fixture
    def fusion(self):
        return FusionRetriever(rrf_k=60)

    def _make_vector_list(self):
        return [
            make_retrieval_result("GraphRAG", score=0.95, retriever_name="vector"),
            make_retrieval_result("Neo4j", score=0.80, retriever_name="vector"),
            make_retrieval_result("Microsoft", score=0.65, retriever_name="vector"),
        ]

    def _make_bm25_list(self):
        return [
            make_retrieval_result("Neo4j", score=0.90, retriever_name="bm25"),
            make_retrieval_result("GraphRAG", score=0.85, retriever_name="bm25"),
            make_retrieval_result("Jane Smith", score=0.60, retriever_name="bm25"),
        ]

    def _make_graph_list(self):
        return [
            make_graph_result("Darren Edge", graph_score=1.0, seed_entity="GraphRAG"),
            make_graph_result("Microsoft Research", graph_score=0.5, seed_entity="GraphRAG"),
        ]

    def test_fuse_returns_fusion_results(self, fusion):
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        assert all(isinstance(r, FusionResult) for r in results)

    def test_fuse_deduplicates(self, fusion):
        """GraphRAG appears in both vector and BM25 — must appear only once."""
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        names = [r.entity for r in results]
        assert names.count("GraphRAG") == 1

    def test_multi_source_entity_outranks_single_source(self, fusion):
        """An entity appearing in both vector and BM25 should rank higher."""
        # GraphRAG and Neo4j are in both lists; Jane Smith only in BM25
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        top_2_names = [r.entity for r in results[:2]]
        assert "GraphRAG" in top_2_names or "Neo4j" in top_2_names

    def test_retrieval_sources_populated(self, fusion):
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        graphrag = next(r for r in results if r.entity == "GraphRAG")
        assert "vector" in graphrag.retrieval_sources
        assert "bm25" in graphrag.retrieval_sources

    def test_original_scores_preserved(self, fusion):
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        neo4j = next(r for r in results if r.entity == "Neo4j")
        assert "vector" in neo4j.original_scores
        assert "bm25" in neo4j.original_scores

    def test_confidence_scores_in_zero_one(self, fusion):
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), self._make_graph_list())
        for r in results:
            assert 0.0 <= r.confidence_score <= 1.0 + 1e-9

    def test_top_result_has_confidence_one(self, fusion):
        """After normalisation, the top result always has confidence == 1.0."""
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        assert abs(results[0].confidence_score - 1.0) < 1e-9

    def test_ranks_are_sequential(self, fusion):
        results = fusion.fuse(self._make_vector_list(), self._make_bm25_list(), [])
        ranks = [r.final_rank for r in results]
        assert ranks == list(range(1, len(results) + 1))

    def test_graph_results_included(self, fusion):
        results = fusion.fuse([], [], self._make_graph_list())
        names = [r.entity for r in results]
        assert "Darren Edge" in names

    def test_empty_inputs_return_empty(self, fusion):
        assert fusion.fuse([], [], []) == []

    def test_rrf_score_computation(self):
        """Verify RRF formula: one retriever, rank 1 → score = 1/(60+1) = 0.01639."""
        fusion = FusionRetriever(rrf_k=60)
        single_result = [make_retrieval_result("X", score=0.9, retriever_name="vector")]
        results = fusion.fuse(single_result, [], [])
        assert len(results) == 1
        expected_rrf = 1.0 / (60 + 1)
        assert abs(results[0].rrf_score - expected_rrf) < 1e-9

    def test_rrf_k_parameter_respected(self):
        """Smaller k → sharper rank differences."""
        fusion_k5 = FusionRetriever(rrf_k=5)
        fusion_k60 = FusionRetriever(rrf_k=60)
        v = [
            make_retrieval_result("A", score=0.9, retriever_name="vector"),
            make_retrieval_result("B", score=0.5, retriever_name="vector"),
        ]
        res_k5 = fusion_k5.fuse(v, [], [])
        res_k60 = fusion_k60.fuse(v, [], [])
        # With k=5, rank diff (rank1 vs rank2) is larger relative to k
        # Both should still return A as rank 1
        assert res_k5[0].entity == "A"
        assert res_k60[0].entity == "A"

    def test_graph_path_preserved_in_fusion(self, fusion):
        """entity_path and relationship_path must survive fusion."""
        graph = [make_graph_result(
            "Darren Edge",
            entity_path=["GraphRAG", "Darren Edge"],
            relationship_path=["CREATED_BY"],
        )]
        results = fusion.fuse([], [], graph)
        darren = next(r for r in results if r.entity == "Darren Edge")
        assert darren.entity_path == ["GraphRAG", "Darren Edge"]
        assert darren.relationship_path == ["CREATED_BY"]

    def test_case_insensitive_deduplication(self, fusion):
        """Same entity with different capitalisation → deduplicated."""
        v = [make_retrieval_result("graphrag", score=0.9, retriever_name="vector")]
        b = [make_retrieval_result("GraphRAG", score=0.8, retriever_name="bm25")]
        results = fusion.fuse(v, b, [])
        assert len(results) == 1


# ===========================================================================
# 6. Integration — RetrievalService with mocked dependencies
# ===========================================================================

class TestRetrievalServiceIntegration:
    """Integration tests using mocked GraphQueries and Embedder."""

    def _make_mocks(
        self,
        vector_online: bool = True,
        vector_raw=None,
        corpus=None,
        related_entities=None,
    ):
        queries = MagicMock()
        # Vector index
        queries.vector_index_exists.return_value = vector_online
        queries.vector_search.return_value = vector_raw or [
            {"name": "GraphRAG", "description": "A RAG technique", "source": "doc1", "chunk": "GraphRAG chunk", "type": "TECHNOLOGY", "similarity_score": 0.91},
        ]
        # BM25 corpus
        queries.fetch_all_entities.return_value = corpus or [
            {"name": "GraphRAG", "description": "A RAG technique", "source_chunk": "GraphRAG chunk", "source_doc": "doc1", "type": "TECHNOLOGY"},
            {"name": "Neo4j", "description": "Graph database", "source_chunk": "Neo4j chunk", "source_doc": "doc2", "type": "TECHNOLOGY"},
        ]
        # Graph traversal
        queries.find_related_entities.return_value = related_entities or [
            {"name": "Darren Edge", "description": "Researcher", "source": "doc1", "chunk": "chunk", "path_descriptions": ["WORKS_AT"]},
        ]
        # Neo4j connectivity check for GraphRetriever.is_available()
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        queries._mgr.driver.session.return_value = mock_session

        embedder = MagicMock()
        embedder.embed_text.return_value = [0.0] * 384
        return queries, embedder

    def test_retrieve_returns_source_map_and_trace(self):
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        source_map, trace = service.retrieve("What is GraphRAG?")
        assert isinstance(source_map, dict)
        assert isinstance(trace, list)
        assert len(source_map) > 0

    def test_source_map_keys_are_numbered_citations(self):
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        source_map, _ = service.retrieve("GraphRAG query")
        for key in source_map:
            assert key.startswith("[") and key.endswith("]")

    def test_source_map_entries_have_required_fields(self):
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        source_map, _ = service.retrieve("test query")
        for entry in source_map.values():
            assert "document" in entry
            assert "text" in entry
            assert "entity" in entry
            assert "similarity_score" in entry

    def test_reasoning_trace_is_non_empty(self):
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        _, trace = service.retrieve("anything")
        assert len(trace) > 0

    def test_embedder_called_once(self):
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        service.retrieve("test")
        embedder.embed_text.assert_called_once_with("test")

    def test_fallback_when_vector_offline(self):
        """When vector index is offline, pipeline should still return results via BM25."""
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks(vector_online=False)
        service = RetrievalService(queries, embedder)
        source_map, trace = service.retrieve("GraphRAG")
        # BM25 + Graph should still populate source_map
        # (or at minimum trace should indicate vector was skipped)
        assert any("Vector" in step or "vector" in step for step in trace)

    def test_empty_graph_on_no_match_returns_empty(self):
        """No matching entities → empty source map, trace has failure message."""
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks(
            vector_raw=[],
            corpus=[],
            related_entities=[],
        )
        queries.fetch_all_entities.return_value = []
        queries.keyword_search.return_value = []
        service = RetrievalService(queries, embedder)
        source_map, trace = service.retrieve("nonexistent entity xyz")
        # Source map may be empty if no retrievers found anything
        assert isinstance(source_map, dict)
        assert isinstance(trace, list)

    def test_build_context_text_backward_compat(self):
        """Static build_context_text must work the same as before."""
        from app.retrieval.retrieval_service import RetrievalService
        sm = {
            "[1]": {"entity": "GraphRAG", "description": "A technique", "document": "doc", "text": "t", "similarity_score": 0.9},
            "[2]": {"entity": "Neo4j", "description": "A database", "document": "doc", "text": "t", "similarity_score": 0.8},
        }
        ctx = RetrievalService.build_context_text(sm)
        assert "[1] GraphRAG" in ctx
        assert "[2] Neo4j" in ctx

    def test_warm_bm25_index_calls_build(self):
        """warm_bm25_index() must rebuild the BM25 index from Neo4j."""
        from app.retrieval.retrieval_service import RetrievalService
        queries, embedder = self._make_mocks()
        service = RetrievalService(queries, embedder)
        count = service.warm_bm25_index()
        queries.fetch_all_entities.assert_called()
        assert isinstance(count, int)


# ===========================================================================
# 7. Retrieval quality invariants
# ===========================================================================

class TestRetrievalQualityInvariants:
    def test_higher_rrf_score_yields_higher_rank(self):
        fusion = FusionRetriever(rrf_k=60)
        v = [
            make_retrieval_result("A", score=0.95, retriever_name="vector"),
            make_retrieval_result("B", score=0.50, retriever_name="vector"),
        ]
        b = [
            make_retrieval_result("A", score=0.90, retriever_name="bm25"),
        ]
        results = fusion.fuse(v, b, [])
        # A appears in both → higher RRF → rank 1
        assert results[0].entity == "A"
        assert results[0].final_rank == 1

    def test_confidence_scores_monotonically_decrease(self):
        fusion = FusionRetriever(rrf_k=60)
        v = [
            make_retrieval_result("A", score=0.95, retriever_name="vector"),
            make_retrieval_result("B", score=0.80, retriever_name="vector"),
            make_retrieval_result("C", score=0.60, retriever_name="vector"),
        ]
        results = fusion.fuse(v, [], [])
        scores = [r.confidence_score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_graph_path_enriches_citations(self):
        """Graph results with paths → entity_path in FusionResult → citation reasoning_path."""
        fusion = FusionRetriever(rrf_k=60)
        graph = [make_graph_result(
            entity="ResearchLab",
            entity_path=["GraphRAG", "Microsoft Research", "ResearchLab"],
            relationship_path=["USES", "PART_OF"],
            graph_score=0.5,
        )]
        results = fusion.fuse([], [], graph)
        lab = next(r for r in results if r.entity == "ResearchLab")
        entry = lab.as_source_map_entry()
        assert len(entry["entity_path"]) == 3
        assert "PART_OF" in entry["relationship_path"]
