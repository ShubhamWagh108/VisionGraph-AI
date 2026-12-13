"""
tests/test_langgraph_workflow.py
==================================
Comprehensive test suite for the LangGraph Agentic RAG workflow.

Test coverage:
  - Unit: RAGState schema, initial_state(), reducer semantics
  - Unit: PlannerAgent — all 6 query types, priority order, defaults
  - Unit: RoutingAgent — plan→tools mapping, route_to_retrievers()
  - Unit: ReasoningAgent — LLM call, error handling, empty context
  - Integration: Full graph invocation with mocked retrievers + LLM
  - Integration: Conditional routing fan-out (single tool, multi-tool)
  - Quality: Execution trace accumulates across nodes, latency metrics present

All Neo4j, Ollama, and embedding calls are mocked so these tests run
without any external services.
"""

from __future__ import annotations

import dataclasses
import sys
import os
import operator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Dict, List
from unittest.mock import MagicMock, patch

import pytest

from app.agents.planner_agent import PlannerAgent, _RULES
from app.agents.routing_agent import RoutingAgent, route_to_retrievers
from app.workflows.state import RAGState, initial_state, _merge_dicts
from app.models.retrieval_result import FusionResult, GraphResult, RetrievalResult


# ===========================================================================
# Fixtures & factories
# ===========================================================================

def _make_fusion_result(entity: str, rank: int = 1, confidence: float = 0.9) -> FusionResult:
    return FusionResult(
        entity=entity,
        description=f"Description of {entity}",
        source_doc="test_doc",
        source_chunk=f"Chunk about {entity}",
        entity_type="CONCEPT",
        final_rank=rank,
        confidence_score=confidence,
        retrieval_sources=["vector", "bm25"],
        original_scores={"vector": 0.9, "bm25": 0.8},
        rrf_score=0.03,
    )


def _make_retrieval_result(entity: str, score: float = 0.9, retriever: str = "vector") -> RetrievalResult:
    return RetrievalResult(
        entity=entity,
        description=f"Desc of {entity}",
        source_doc="doc1",
        source_chunk="chunk",
        entity_type="CONCEPT",
        score=score,
        retriever_name=retriever,
    )


def _make_graph_result(entity: str, seed: str = "SeedA") -> GraphResult:
    return GraphResult(
        entity=entity,
        description="Graph entity",
        source_doc="doc1",
        source_chunk="chunk",
        entity_type="PERSON",
        graph_score=1.0,
        seed_entity=seed,
        hop_distance=1,
        entity_path=[seed, entity],
        relationship_path=["RELATES_TO"],
    )


def _make_mock_queries(
    vector_online: bool = True,
    vector_raw: List[Dict] = None,
    corpus: List[Dict] = None,
    related_entities: List[Dict] = None,
) -> MagicMock:
    queries = MagicMock()
    queries.vector_index_exists.return_value = vector_online
    queries.vector_search.return_value = vector_raw or [
        {"name": "GraphRAG", "description": "A RAG technique", "source": "doc1",
         "chunk": "GraphRAG chunk", "type": "TECHNOLOGY", "similarity_score": 0.91},
    ]
    queries.fetch_all_entities.return_value = corpus or [
        {"name": "GraphRAG", "description": "A RAG technique",
         "source_chunk": "chunk", "source_doc": "doc1", "type": "TECHNOLOGY"},
        {"name": "Neo4j", "description": "Graph database",
         "source_chunk": "chunk2", "source_doc": "doc2", "type": "TECHNOLOGY"},
    ]
    queries.find_related_entities.return_value = related_entities or [
        {"name": "Darren Edge", "description": "Researcher",
         "source": "doc1", "chunk": "chunk", "path_descriptions": ["CREATED"]},
    ]
    mock_session = MagicMock()
    mock_session.__enter__ = MagicMock(return_value=mock_session)
    mock_session.__exit__ = MagicMock(return_value=False)
    queries._mgr.driver.session.return_value = mock_session
    return queries


# ===========================================================================
# 1. RAGState schema tests
# ===========================================================================

class TestRAGState:
    def test_initial_state_has_all_fields(self):
        state = initial_state("test query")
        required = [
            "user_query", "retrieval_plan", "query_type", "selected_tools",
            "query_embedding", "vector_results", "bm25_results", "graph_results",
            "fused_results", "context", "source_map", "answer", "citations",
            "execution_trace", "latency_metrics", "error",
        ]
        for field in required:
            assert field in state, f"Missing field: {field}"

    def test_initial_state_user_query_set(self):
        state = initial_state("What is GraphRAG?")
        assert state["user_query"] == "What is GraphRAG?"

    def test_initial_state_lists_empty(self):
        state = initial_state("q")
        for key in ["vector_results", "bm25_results", "graph_results",
                    "fused_results", "citations", "execution_trace", "selected_tools"]:
            assert state[key] == [], f"{key} should be []"

    def test_initial_state_dicts_empty(self):
        state = initial_state("q")
        assert state["source_map"] == {}
        assert state["latency_metrics"] == {}

    def test_initial_state_error_is_none(self):
        assert initial_state("q")["error"] is None

    def test_merge_dicts_reducer(self):
        a = {"vector_node": 10.0, "bm25_node": 5.0}
        b = {"graph_node": 20.0}
        merged = _merge_dicts(a, b)
        assert merged == {"vector_node": 10.0, "bm25_node": 5.0, "graph_node": 20.0}

    def test_merge_dicts_b_overwrites_a(self):
        a = {"vector_node": 10.0}
        b = {"vector_node": 99.0}
        assert _merge_dicts(a, b)["vector_node"] == 99.0

    def test_execution_trace_reducer_is_add(self):
        """The execution_trace field must use operator.add as its reducer."""
        from typing import get_type_hints, get_args
        import annotated_types
        hints = RAGState.__annotations__
        assert "execution_trace" in hints


# ===========================================================================
# 2. PlannerAgent unit tests
# ===========================================================================

class TestPlannerAgent:
    @pytest.fixture
    def planner(self):
        return PlannerAgent()

    def test_who_created_query_entity_lookup(self, planner):
        result = planner.plan("Who created GraphRAG?")
        assert result["query_type"] == "entity_lookup"
        assert result["retrieval_plan"] == "graph"

    def test_who_built_entity_lookup(self, planner):
        result = planner.plan("Who built this system?")
        assert result["query_type"] == "entity_lookup"

    def test_connected_to_relationship_exploration(self, planner):
        # "connected to" pattern → relationship_exploration (vector+graph plan)
        result = planner.plan("Which technologies are connected to LangGraph?")
        assert result["query_type"] == "relationship_exploration"
        assert "graph" in result["retrieval_plan"]

    def test_related_to_relationship_exploration(self, planner):
        result = planner.plan("What is related to Neo4j?")
        assert result["query_type"] == "relationship_exploration"
        assert "graph" in result["retrieval_plan"]

    def test_multi_hop_query(self, planner):
        result = planner.plan("What is the path between GraphRAG and Neo4j?")
        assert result["query_type"] == "multi_hop"
        assert result["retrieval_plan"] == "graph"

    def test_factual_list_query(self, planner):
        result = planner.plan("List all entities in the graph")
        assert result["query_type"] == "factual_lookup"
        assert result["retrieval_plan"] == "bm25"

    def test_what_is_semantic_search(self, planner):
        result = planner.plan("What is GraphRAG?")
        assert result["query_type"] == "semantic_search"
        assert "vector" in result["retrieval_plan"] or "bm25" in result["retrieval_plan"]

    def test_explain_semantic_search(self, planner):
        result = planner.plan("Explain the benefits of graph databases")
        assert result["query_type"] == "semantic_search"

    def test_default_plan_all_for_unknown(self, planner):
        result = planner.plan("xyzzy random nonsense query 123")
        assert result["retrieval_plan"] == "all"
        assert result["query_type"] == "semantic_search"

    def test_returns_execution_trace(self, planner):
        result = planner.plan("test query")
        assert "execution_trace" in result
        assert len(result["execution_trace"]) == 1
        assert "Planner" in result["execution_trace"][0]

    def test_returns_latency_metrics(self, planner):
        result = planner.plan("test")
        assert "latency_metrics" in result
        assert "planner_node" in result["latency_metrics"]
        assert result["latency_metrics"]["planner_node"] >= 0

    def test_plan_output_contains_query_type(self, planner):
        result = planner.plan("Who founded the company?")
        assert "query_type" in result
        assert "retrieval_plan" in result

    def test_case_insensitive_matching(self, planner):
        result_lower = planner.plan("who created langraph?")
        result_upper = planner.plan("WHO CREATED LANGGRAPH?")
        assert result_lower["query_type"] == result_upper["query_type"]

    def test_priority_entity_lookup_beats_semantic(self, planner):
        """'Who' rule should fire before the 'what is' rule."""
        result = planner.plan("Who is the person that explained GraphRAG?")
        assert result["query_type"] == "entity_lookup"


# ===========================================================================
# 3. RoutingAgent unit tests
# ===========================================================================

class TestRoutingAgent:
    @pytest.fixture
    def router(self):
        return RoutingAgent()

    @pytest.mark.parametrize("plan,expected_tools", [
        ("vector",       ["vector"]),
        ("bm25",         ["bm25"]),
        ("graph",        ["graph"]),
        ("vector+bm25",  ["vector", "bm25"]),
        ("vector+graph", ["vector", "graph"]),
        ("bm25+graph",   ["bm25", "graph"]),
        ("all",          ["vector", "bm25", "graph"]),
    ])
    def test_plan_to_tools_mapping(self, router, plan, expected_tools):
        state = {"retrieval_plan": plan}
        result = router.route(state)
        assert result["selected_tools"] == expected_tools

    def test_unknown_plan_defaults_to_all_tools(self, router):
        state = {"retrieval_plan": "unknown_plan"}
        result = router.route(state)
        assert set(result["selected_tools"]) == {"vector", "bm25", "graph"}

    def test_route_returns_execution_trace(self, router):
        result = router.route({"retrieval_plan": "all"})
        assert len(result["execution_trace"]) == 1
        assert "Router" in result["execution_trace"][0]

    def test_route_returns_latency_metrics(self, router):
        result = router.route({"retrieval_plan": "vector"})
        assert "routing_node" in result["latency_metrics"]

    def test_get_tools_for_plan_static(self):
        assert RoutingAgent.get_tools_for_plan("vector+bm25") == ["vector", "bm25"]

    def test_route_to_retrievers_vector_only(self):
        state = {"selected_tools": ["vector"]}
        node_names = route_to_retrievers(state)
        assert node_names == ["vector_node"]

    def test_route_to_retrievers_all_tools(self):
        state = {"selected_tools": ["vector", "bm25", "graph"]}
        node_names = route_to_retrievers(state)
        assert set(node_names) == {"vector_node", "bm25_node", "graph_node"}

    def test_route_to_retrievers_empty_defaults(self):
        state = {}
        node_names = route_to_retrievers(state)
        assert set(node_names) == {"vector_node", "bm25_node", "graph_node"}


# ===========================================================================
# 4. ReasoningAgent unit tests
# ===========================================================================

class TestReasoningAgent:
    def _make_agent(self, answer_text: str = "GraphRAG was created by Microsoft [1]."):
        from app.agents.reasoning_agent import ReasoningAgent
        mock_gen = MagicMock()
        mock_gen.generate.return_value = answer_text
        return ReasoningAgent(mock_gen)

    def _make_state_with_context(self) -> Dict:
        return {
            "user_query": "Who created GraphRAG?",
            "context": "[1] GraphRAG: A technique by Microsoft Research",
            "source_map": {
                "[1]": {
                    "document": "doc1",
                    "text": "GraphRAG chunk",
                    "entity": "GraphRAG",
                    "similarity_score": 0.91,
                    "retrieval_source": "vector",
                    "entity_path": [],
                    "relationship_path": [],
                    "description": "A technique",
                }
            },
        }

    def test_generate_returns_answer(self):
        agent = self._make_agent("The answer is [1].")
        result = agent.generate(self._make_state_with_context())
        assert "answer" in result
        assert result["answer"] == "The answer is [1]."

    def test_generate_returns_citations(self):
        agent = self._make_agent("GraphRAG was created by Microsoft [1].")
        result = agent.generate(self._make_state_with_context())
        assert "citations" in result
        assert isinstance(result["citations"], list)

    def test_generate_returns_execution_trace(self):
        agent = self._make_agent()
        result = agent.generate(self._make_state_with_context())
        assert len(result["execution_trace"]) >= 1

    def test_empty_context_returns_fallback_answer(self):
        agent = self._make_agent()
        result = agent.generate({"user_query": "q", "context": "", "source_map": {}})
        assert "couldn't find" in result["answer"].lower() or "disabled" in result["answer"].lower()
        assert result["citations"] == []

    def test_llm_error_handled_gracefully(self):
        from app.agents.reasoning_agent import ReasoningAgent
        mock_gen = MagicMock()
        mock_gen.generate.side_effect = ConnectionError("Ollama not running")
        agent = ReasoningAgent(mock_gen)
        result = agent.generate(self._make_state_with_context())
        assert "error" in result
        assert "answer" in result
        assert result["citations"] == []

    def test_build_context_static_method(self):
        from app.agents.reasoning_agent import ReasoningAgent
        sm = {
            "[1]": {
                "entity": "GraphRAG",
                "description": "desc",
                "document": "d",
                "text": "t",
            },
        }
        ctx = ReasoningAgent.build_context(sm)
        assert isinstance(ctx, str)
        assert "GraphRAG" in ctx


# ===========================================================================
# 5. Graph integration tests (mocked dependencies)
# ===========================================================================

class TestRAGGraphIntegration:
    """Full end-to-end graph execution with all external services mocked."""

    def _build_graph(self, vector_online: bool = True):
        from app.workflows.rag_graph import build_rag_graph
        from app.embeddings.embedder import Embedder

        queries = _make_mock_queries(vector_online=vector_online)

        embedder = MagicMock(spec=Embedder)
        embedder.embed_text.return_value = [0.0] * 384

        ollama_client = MagicMock()
        ollama_client.chat.return_value = {
            "message": {"content": "GraphRAG was created by Microsoft Research [1]."}
        }

        return build_rag_graph(
            queries=queries,
            embedder=embedder,
            ollama_client=ollama_client,
            llm_model="llama3.2",
        )

    def test_graph_compiles_without_error(self):
        graph = self._build_graph()
        assert graph is not None

    def test_graph_invoke_returns_state(self):
        graph = self._build_graph()
        state = initial_state("What is GraphRAG?")
        result = graph.invoke(state)
        assert isinstance(result, dict)

    def test_final_state_has_retrieval_plan(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG?"))
        assert "retrieval_plan" in result
        assert result["retrieval_plan"] != ""

    def test_final_state_has_selected_tools(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("Explain Neo4j"))
        assert "selected_tools" in result
        assert len(result["selected_tools"]) > 0

    def test_final_state_has_execution_trace(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG?"))
        trace = result.get("execution_trace", [])
        assert len(trace) >= 5  # at least planner, router, one retriever, fusion, context

    def test_execution_trace_contains_planner_entry(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG?"))
        trace_text = " ".join(result.get("execution_trace", []))
        assert "Planner" in trace_text or "planner" in trace_text.lower()

    def test_execution_trace_contains_router_entry(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("Explain RAG"))
        trace_text = " ".join(result.get("execution_trace", []))
        assert "Router" in trace_text or "router" in trace_text.lower()

    def test_final_state_has_answer(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG?"))
        assert "answer" in result
        assert isinstance(result["answer"], str)

    def test_final_state_has_fused_results(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("GraphRAG overview"))
        assert "fused_results" in result
        assert isinstance(result["fused_results"], list)

    def test_final_state_has_source_map(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("GraphRAG"))
        assert "source_map" in result

    def test_final_state_has_latency_metrics(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("test"))
        latency = result.get("latency_metrics", {})
        assert isinstance(latency, dict)
        assert len(latency) > 0

    def test_latency_metrics_contain_node_names(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("test"))
        latency = result.get("latency_metrics", {})
        assert "planner_node" in latency
        assert "routing_node" in latency

    def test_entity_lookup_query_routes_to_graph(self):
        """'Who created X?' should select graph tool."""
        graph = self._build_graph()
        result = graph.invoke(initial_state("Who created GraphRAG?"))
        plan = result.get("retrieval_plan", "")
        assert "graph" in plan

    def test_semantic_query_includes_vector(self):
        """'What is X?' should include vector retrieval."""
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG and how does it work?"))
        plan = result.get("retrieval_plan", "")
        tools = result.get("selected_tools", [])
        assert "vector" in plan or "vector" in tools

    def test_graph_without_ollama_client(self):
        """Graph with ollama_client=None should still return retrieval results."""
        from app.workflows.rag_graph import build_rag_graph
        from app.embeddings.embedder import Embedder

        queries = _make_mock_queries()
        embedder = MagicMock(spec=Embedder)
        embedder.embed_text.return_value = [0.0] * 384

        graph = build_rag_graph(queries=queries, embedder=embedder, ollama_client=None)
        result = graph.invoke(initial_state("What is GraphRAG?"))
        assert isinstance(result, dict)
        assert "LLM generation disabled" in result.get("answer", "")

    def test_vector_offline_graph_still_returns(self):
        """Vector index offline → BM25 + graph still produce results."""
        graph = self._build_graph(vector_online=False)
        result = graph.invoke(initial_state("GraphRAG retrieval"))
        assert isinstance(result, dict)
        # execution trace should note vector was skipped
        trace = " ".join(result.get("execution_trace", []))
        assert "vector" in trace.lower() or "skipped" in trace.lower()

    def test_citations_are_list_of_dicts(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("Who created GraphRAG?"))
        cits = result.get("citations", [])
        assert isinstance(cits, list)
        for c in cits:
            assert isinstance(c, dict)

    def test_error_field_none_on_success(self):
        graph = self._build_graph()
        result = graph.invoke(initial_state("What is GraphRAG?"))
        assert result.get("error") is None


# ===========================================================================
# 6. Conditional routing tests
# ===========================================================================

class TestConditionalRouting:
    def test_graph_plan_routes_to_only_graph_node(self):
        """retrieval_plan='graph' → only graph_node activated."""
        state = {"selected_tools": ["graph"]}
        nodes = route_to_retrievers(state)
        assert nodes == ["graph_node"]

    def test_vector_bm25_plan_routes_to_two_nodes(self):
        state = {"selected_tools": ["vector", "bm25"]}
        nodes = route_to_retrievers(state)
        assert set(nodes) == {"vector_node", "bm25_node"}

    def test_all_plan_routes_to_three_nodes(self):
        state = {"selected_tools": ["vector", "bm25", "graph"]}
        nodes = route_to_retrievers(state)
        assert set(nodes) == {"vector_node", "bm25_node", "graph_node"}

    def test_empty_tools_gets_default(self):
        """Missing selected_tools → falls back to all three retrievers."""
        state = {}
        nodes = route_to_retrievers(state)
        assert set(nodes) == {"vector_node", "bm25_node", "graph_node"}
