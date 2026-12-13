"""
app.workflows.rag_graph
========================
LangGraph ``StateGraph`` definition for the Agentic RAG workflow.

Graph topology
--------------

    START
      │
      ▼
  planner_node          ← PlannerAgent.plan()
      │
      ▼
  routing_node          ← RoutingAgent.route()
      │
      ├──[vector]──▶ vector_node      ← VectorRetriever.search_by_embedding()
      ├──[bm25]────▶ bm25_node        ← BM25Retriever.search()
      └──[graph]───▶ graph_node       ← GraphRetriever.search_from_seeds()
                                              (all join at fusion_node)
      ▼
  fusion_node           ← FusionRetriever.fuse()
      │
      ▼
  context_builder_node  ← RetrievalService.build_context_text()
      │
      ▼
  reasoning_node        ← ReasoningAgent.generate()
      │
      ▼
  citation_verify_node  ← CitationVerifier.verify()  (final trace entry)
      │
      ▼
    END

Conditional fan-out
-------------------
After ``routing_node``, ``add_conditional_edges`` calls ``route_to_retrievers``
which returns a list of node names (e.g. ``["vector_node", "bm25_node"]``).
LangGraph dispatches to each named node; all retrieval nodes then converge
on ``fusion_node`` via explicit edges.

LangSmith observability
-----------------------
When ``LANGSMITH_API_KEY`` is set in the environment, LangSmith tracing is
automatically enabled at graph compile time via the
``LANGCHAIN_TRACING_V2=true`` protocol that ``langgraph`` honours.

No LangSmith account is required — the graph functions identically without
the env var.

Factory function
----------------
Call ``build_rag_graph(queries, embedder, ollama_client)`` to obtain a
compiled, invocable graph.  Pass ``None`` for ``ollama_client`` if you only
need retrieval (the reasoning + citation nodes will be skipped gracefully).

Usage::

    graph = build_rag_graph(queries, embedder, ollama_client)
    final_state = graph.invoke(initial_state("What is GraphRAG?"))
    print(final_state["answer"])
"""

from __future__ import annotations

import dataclasses
import os
import time
from typing import Dict, List, Optional

from langgraph.graph import END, START, StateGraph

from app.agents.planner_agent import PlannerAgent
from app.agents.reasoning_agent import ReasoningAgent
from app.agents.routing_agent import RoutingAgent, route_to_retrievers
from app.embeddings.embedder import Embedder
from app.generation.answer_generator import AnswerGenerator
from app.graph.graph_queries import GraphQueries
from app.models.retrieval_result import FusionResult, GraphResult, RetrievalResult
from app.retrieval.bm25_retriever import BM25Retriever
from app.retrieval.fusion_retriever import FusionRetriever
from app.retrieval.graph_retriever import GraphRetriever
from app.retrieval.retrieval_service import RetrievalService
from app.retrieval.vector_retriever import VectorRetriever
from app.utils.config import get_config
from app.utils.logger import get_logger
from app.workflows.state import RAGState

log = get_logger(__name__)
_cfg = get_config()


# ===========================================================================
# LangSmith hook (optional — activates only when LANGSMITH_API_KEY is set)
# ===========================================================================

def _configure_langsmith() -> None:
    """Enable LangSmith tracing if API key is present in environment.

    No-op if ``LANGSMITH_API_KEY`` is not set — the graph works identically
    without LangSmith.

    # LANGSMITH_HOOK: To enable full tracing, set these environment variables:
    #   LANGSMITH_API_KEY=<your_key>
    #   LANGCHAIN_TRACING_V2=true
    #   LANGCHAIN_PROJECT=knowledge-intelligence-platform
    """
    if os.environ.get("LANGSMITH_API_KEY"):
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault(
            "LANGCHAIN_PROJECT", "knowledge-intelligence-platform"
        )
        log.info("LangSmith tracing enabled (project: knowledge-intelligence-platform)")
    else:
        log.debug("LangSmith: LANGSMITH_API_KEY not set — tracing disabled")


# ===========================================================================
# Node factory helpers
# ===========================================================================

def _make_planner_node(planner: PlannerAgent):
    """Return a LangGraph node function for query planning."""

    def planner_node(state: RAGState) -> Dict:
        query = state.get("user_query", "")
        log.debug("planner_node: query='%s'", query[:80])
        return planner.plan(query)

    planner_node.__name__ = "planner_node"
    return planner_node


def _make_routing_node(router: RoutingAgent):
    """Return a LangGraph node function for tool routing."""

    def routing_node(state: RAGState) -> Dict:
        return router.route(state)

    routing_node.__name__ = "routing_node"
    return routing_node


def _make_vector_node(vector_retriever: VectorRetriever, embedder: Embedder):
    """Return a LangGraph node function for vector retrieval."""

    def vector_node(state: RAGState) -> Dict:
        from app.retrieval.chunk_store import chunk_store
        t0 = time.perf_counter()
        query = state.get("user_query", "")
        embedding = embedder.embed_text(query)

        results: List[RetrievalResult] = []

        # Try Neo4j first
        if vector_retriever.is_available():
            try:
                results = vector_retriever.search_by_embedding(embedding, top_k=_cfg.vector_top_k)
            except Exception as exc:
                log.warning("vector_node: Neo4j search failed — %s", exc)

        # Fallback: in-memory chunk store (works when Neo4j is offline)
        if not results and chunk_store.is_populated():
            log.info("vector_node: using in-memory chunk store fallback")
            raw_chunks = chunk_store.search_by_embedding(embedding, top_k=_cfg.vector_top_k)
            for i, c in enumerate(raw_chunks):
                results.append(RetrievalResult(
                    entity=c.get("source_name", "Document"),
                    description=c.get("content", "")[:500],
                    source_doc=c.get("source_name", "Document"),
                    source_chunk=c.get("content", ""),
                    entity_type="CONCEPT",
                    score=max(0.0, 1.0 - i * 0.05),
                    retriever_name="vector_inmemory",
                ))

        elapsed = (time.perf_counter() - t0) * 1000
        result_dicts = [dataclasses.asdict(r) for r in results]

        top_score = results[0].score if results else 0.0
        backend = "neo4j" if vector_retriever.is_available() else "in-memory"
        trace = (
            f"🗂️  vector_node ({backend}): {len(results)} results | "
            f"top_score={top_score:.3f} | latency={elapsed:.0f} ms"
        )
        log.info("vector_node: %d results (%.0f ms)", len(results), elapsed)

        return {
            "query_embedding": embedding,
            "vector_results": result_dicts,
            "execution_trace": [trace],
            "latency_metrics": {"vector_node": elapsed},
        }

    vector_node.__name__ = "vector_node"
    return vector_node


def _make_bm25_node(bm25_retriever: BM25Retriever):
    """Return a LangGraph node function for BM25 retrieval."""

    def bm25_node(state: RAGState) -> Dict:
        from app.retrieval.chunk_store import chunk_store
        t0 = time.perf_counter()
        query = state.get("user_query", "")

        results: List[RetrievalResult] = []
        try:
            results = bm25_retriever.search(query, top_k=_cfg.bm25_top_k)
        except Exception as exc:
            log.warning("bm25_node: search failed — %s", exc)

        # Fallback: in-memory keyword search
        if not results and chunk_store.is_populated():
            log.info("bm25_node: using in-memory keyword fallback")
            raw_chunks = chunk_store.search_by_text(query, top_k=_cfg.bm25_top_k)
            for i, c in enumerate(raw_chunks):
                results.append(RetrievalResult(
                    entity=c.get("source_name", "Document"),
                    description=c.get("content", "")[:500],
                    source_doc=c.get("source_name", "Document"),
                    source_chunk=c.get("content", ""),
                    entity_type="CONCEPT",
                    score=max(0.0, 1.0 - i * 0.05),
                    retriever_name="bm25_inmemory",
                ))

        elapsed = (time.perf_counter() - t0) * 1000
        result_dicts = [dataclasses.asdict(r) for r in results]

        source = (
            "in-memory" if results and "inmemory" in results[0].retriever_name
            else ("keyword_fallback" if results and results[0].retriever_name == "keyword_fallback" else "BM25")
        )
        top_score = results[0].score if results else 0.0
        trace = (
            f"📖 bm25_node ({source}): {len(results)} results | "
            f"top_score={top_score:.3f} | latency={elapsed:.0f} ms"
        )
        log.info("bm25_node: %d results (%.0f ms)", len(results), elapsed)

        return {
            "bm25_results": result_dicts,
            "execution_trace": [trace],
            "latency_metrics": {"bm25_node": elapsed},
        }

    bm25_node.__name__ = "bm25_node"
    return bm25_node



def _make_graph_node(graph_retriever: GraphRetriever):
    """Return a LangGraph node function for graph traversal."""

    def graph_node(state: RAGState) -> Dict:
        t0 = time.perf_counter()

        # Derive seeds from whichever first-pass results are available
        vector_results = state.get("vector_results", [])
        bm25_results = state.get("bm25_results", [])

        seeds: List[str] = []
        seen: set = set()
        for r in (*vector_results, *bm25_results):
            name = r.get("entity", "")
            if name and name.lower() not in seen:
                seen.add(name.lower())
                seeds.append(name)
            if len(seeds) >= _cfg.graph_seed_limit:
                break

        if not seeds:
            elapsed = (time.perf_counter() - t0) * 1000
            trace = "🔗 graph_node: no seeds available — skipped"
            log.info("graph_node: no seeds, skipping traversal")
            return {
                "graph_results": [],
                "execution_trace": [trace],
                "latency_metrics": {"graph_node": elapsed},
            }

        results: List[GraphResult] = graph_retriever.search_from_seeds(
            seeds, hops=_cfg.graph_hop_limit
        )
        elapsed = (time.perf_counter() - t0) * 1000
        result_dicts = [dataclasses.asdict(r) for r in results]

        trace = (
            f"🔗 graph_node: {len(results)} entities from {len(seeds)} seeds | "
            f"hops={_cfg.graph_hop_limit} | latency={elapsed:.0f} ms"
        )
        for r in results[:3]:
            trace_detail = (
                f"  → {r.entity} "
                f"(seed: {r.seed_entity}, hop: {r.hop_distance})"
            )
            log.debug(trace_detail)

        log.info("graph_node: %d results (%.0f ms)", len(results), elapsed)

        return {
            "graph_results": result_dicts,
            "execution_trace": [trace],
            "latency_metrics": {"graph_node": elapsed},
        }

    graph_node.__name__ = "graph_node"
    return graph_node


def _make_fusion_node(fusion_retriever: FusionRetriever):
    """Return a LangGraph node function for RRF fusion."""

    def fusion_node(state: RAGState) -> Dict:
        t0 = time.perf_counter()

        # Deserialise dicts back to typed objects for FusionRetriever
        vector_dicts = state.get("vector_results", [])
        bm25_dicts = state.get("bm25_results", [])
        graph_dicts = state.get("graph_results", [])

        vector_results = [RetrievalResult(**d) for d in vector_dicts]
        bm25_results = [RetrievalResult(**d) for d in bm25_dicts]

        # GraphResult has extra fields — reconstruct carefully
        graph_results: List[GraphResult] = []
        for d in graph_dicts:
            try:
                graph_results.append(GraphResult(**d))
            except TypeError:
                # Fallback: ignore unknown fields from serialisation drift
                known = {k: v for k, v in d.items()
                         if k in GraphResult.__dataclass_fields__}
                graph_results.append(GraphResult(**known))

        fused: List[FusionResult] = fusion_retriever.fuse(
            vector_results, bm25_results, graph_results
        )
        elapsed = (time.perf_counter() - t0) * 1000
        fused_dicts = [dataclasses.asdict(r) for r in fused]

        multi_src = sum(1 for r in fused if len(r.retrieval_sources) > 1)
        top_conf = fused[0].confidence_score if fused else 0.0
        trace = (
            f"⚡ fusion_node: {len(fused)} unique entities | "
            f"multi_source={multi_src} | "
            f"top_confidence={top_conf:.3f} | "
            f"latency={elapsed:.0f} ms"
        )
        log.info("fusion_node: %d fused (%.0f ms)", len(fused), elapsed)

        return {
            "fused_results": fused_dicts,
            "execution_trace": [trace],
            "latency_metrics": {"fusion_node": elapsed},
        }

    fusion_node.__name__ = "fusion_node"
    return fusion_node


def _make_context_builder_node():
    """Return a LangGraph node function for context assembly."""

    def context_builder_node(state: RAGState) -> Dict:
        t0 = time.perf_counter()
        fused_dicts = state.get("fused_results", [])

        if not fused_dicts:
            elapsed = (time.perf_counter() - t0) * 1000
            trace = "❌ context_builder_node: no fused results — context empty"
            return {
                "context": "",
                "source_map": {},
                "execution_trace": [trace],
                "latency_metrics": {"context_builder_node": elapsed},
            }

        # Build source_map from fused results
        source_map: Dict[str, Dict] = {}
        for i, fd in enumerate(fused_dicts, start=1):
            key = f"[{i}]"
            source_map[key] = {
                "document": fd.get("source_doc", ""),
                "text": fd.get("source_chunk", ""),
                "entity": fd.get("entity", ""),
                "similarity_score": fd.get("confidence_score", 0.0),
                "retrieval_source": ", ".join(fd.get("retrieval_sources", [])),
                "entity_path": fd.get("entity_path", []),
                "relationship_path": fd.get("relationship_path", []),
                "description": fd.get("description", ""),
            }

        context = RetrievalService.build_context_text(source_map)
        elapsed = (time.perf_counter() - t0) * 1000
        trace = (
            f"📄 context_builder_node: {len(source_map)} citable entries | "
            f"{len(context)} chars | latency={elapsed:.0f} ms"
        )
        log.info(
            "context_builder_node: %d entries, %d chars (%.0f ms)",
            len(source_map), len(context), elapsed,
        )

        return {
            "context": context,
            "source_map": source_map,
            "execution_trace": [trace],
            "latency_metrics": {"context_builder_node": elapsed},
        }

    context_builder_node.__name__ = "context_builder_node"
    return context_builder_node


def _make_reasoning_node(reasoning_agent: ReasoningAgent):
    """Return a LangGraph node function for answer generation."""

    def reasoning_node(state: RAGState) -> Dict:
        return reasoning_agent.generate(state)

    reasoning_node.__name__ = "reasoning_node"
    return reasoning_node


def _make_citation_verify_node():
    """Return a LangGraph node function for final citation verification.

    CitationVerifier is already called inside ReasoningAgent; this node
    adds a summary entry to the execution_trace and records total pipeline
    latency.
    """

    def citation_verify_node(state: RAGState) -> Dict:
        citations = state.get("citations", [])
        source_map = state.get("source_map", {})
        latency = state.get("latency_metrics", {})

        total_ms = sum(latency.values())
        trace = (
            f"✅ citation_verify_node: {len(citations)}/{len(source_map)} "
            f"citations resolved | "
            f"total_pipeline_latency={total_ms:.0f} ms"
        )
        log.info(
            "citation_verify_node: %d citations resolved (total %.0f ms)",
            len(citations), total_ms,
        )
        return {
            "execution_trace": [trace],
        }

    citation_verify_node.__name__ = "citation_verify_node"
    return citation_verify_node


# ===========================================================================
# Graph builder
# ===========================================================================

def build_rag_graph(
    queries: GraphQueries,
    embedder: Embedder,
    ollama_client=None,
    llm_model: Optional[str] = None,
) -> object:
    """Build and compile the LangGraph Agentic RAG workflow.

    Args:
        queries:       Open :class:`GraphQueries` instance.
        embedder:      Shared :class:`Embedder` for query embedding.
        ollama_client: Optional Ollama client.  Pass ``None`` to disable
                       LLM generation (retrieval-only mode).
        llm_model:     Model name override.  Defaults to ``config.llm_model``.

    Returns:
        A compiled LangGraph ``CompiledGraph`` supporting ``.invoke()``,
        ``.stream()``, and ``.get_graph()``.
    """
    _configure_langsmith()

    model = llm_model or _cfg.llm_model

    # ── Instantiate component objects ────────────────────────────────────
    planner = PlannerAgent()
    router = RoutingAgent()
    vector_retriever = VectorRetriever(queries)
    bm25_retriever = BM25Retriever(queries)
    graph_retriever = GraphRetriever(queries)
    fusion_retriever = FusionRetriever()

    reasoning_agent: Optional[ReasoningAgent] = None
    if ollama_client is not None:
        generator = AnswerGenerator(ollama_client, model)
        reasoning_agent = ReasoningAgent(generator)

    # ── Build node functions ──────────────────────────────────────────────
    planner_fn = _make_planner_node(planner)
    routing_fn = _make_routing_node(router)
    vector_fn = _make_vector_node(vector_retriever, embedder)
    bm25_fn = _make_bm25_node(bm25_retriever)
    graph_fn = _make_graph_node(graph_retriever)
    fusion_fn = _make_fusion_node(fusion_retriever)
    context_fn = _make_context_builder_node()
    citation_fn = _make_citation_verify_node()

    if reasoning_agent is not None:
        reasoning_fn = _make_reasoning_node(reasoning_agent)
    else:
        # Retrieval-only fallback node
        def reasoning_fn(state: RAGState) -> Dict:  # type: ignore[misc]
            return {
                "answer": (
                    "LLM generation disabled "
                    "(no ollama_client provided to build_rag_graph)."
                ),
                "citations": [],
                "execution_trace": ["⚠️  reasoning_node: LLM disabled"],
            }

    # ── Construct StateGraph ──────────────────────────────────────────────
    workflow = StateGraph(RAGState)

    # Add nodes
    workflow.add_node("planner_node", planner_fn)
    workflow.add_node("routing_node", routing_fn)
    workflow.add_node("vector_node", vector_fn)
    workflow.add_node("bm25_node", bm25_fn)
    workflow.add_node("graph_node", graph_fn)
    workflow.add_node("fusion_node", fusion_fn)
    workflow.add_node("context_builder_node", context_fn)
    workflow.add_node("reasoning_node", reasoning_fn)
    workflow.add_node("citation_verify_node", citation_fn)

    # Sequential edges: START → planner → routing
    workflow.add_edge(START, "planner_node")
    workflow.add_edge("planner_node", "routing_node")

    # Conditional fan-out: routing → [vector | bm25 | graph] based on selected_tools
    workflow.add_conditional_edges(
        "routing_node",
        route_to_retrievers,
        {
            "vector_node": "vector_node",
            "bm25_node":   "bm25_node",
            "graph_node":  "graph_node",
        },
    )

    # All retrieval nodes converge on fusion
    workflow.add_edge("vector_node", "fusion_node")
    workflow.add_edge("bm25_node", "fusion_node")
    workflow.add_edge("graph_node", "fusion_node")

    # Sequential: fusion → context → reasoning → citations → END
    workflow.add_edge("fusion_node", "context_builder_node")
    workflow.add_edge("context_builder_node", "reasoning_node")
    workflow.add_edge("reasoning_node", "citation_verify_node")
    workflow.add_edge("citation_verify_node", END)

    compiled = workflow.compile()
    log.info("RAG graph compiled successfully (%d nodes)", 9)
    return compiled
