"""
app.workflows.state
====================
RAGState — the single TypedDict that flows through the entire LangGraph
Agentic RAG workflow.

Design principles
-----------------
* **JSON-serialisable**: every field holds Python primitives (str, int, float,
  list, dict) or ``None``.  Dataclass retrieval results are stored as plain
  ``dict`` via ``dataclasses.asdict()`` so LangSmith tracing and checkpointing
  work out of the box.

* **Annotated lists with reducers**: ``execution_trace`` and ``latency_metrics``
  use ``operator.add`` / merge reducers so each node *appends* its entries
  rather than overwriting the field.  All other list fields (result lists,
  citations) use overwrite semantics — each node owns its field completely.

* **Optional fields initialised to sentinel values**: nodes that are skipped
  (e.g. vector_node when vector index is offline) simply do not update their
  output fields; downstream nodes check for empty lists.

Field reference
---------------
Input
    user_query        Raw question from the user.

Planning
    retrieval_plan    Coarse strategy string: one of
                      "vector" | "bm25" | "graph" | "vector+bm25" |
                      "vector+graph" | "all".
    query_type        Fine-grained classification: one of
                      "factual_lookup" | "semantic_search" |
                      "entity_lookup" | "relationship_exploration" |
                      "multi_hop" | "graph_reasoning".
    selected_tools    Ordered list of retriever names the routing agent
                      selected, e.g. ["vector", "bm25"].

Retrieval
    query_embedding   384-dim float list computed once by vector_node and
                      reused by graph_node for seed derivation.
    vector_results    List of serialised RetrievalResult dicts.
    bm25_results      List of serialised RetrievalResult dicts.
    graph_results     List of serialised GraphResult dicts.
    fused_results     List of serialised FusionResult dicts from FusionRetriever.

Generation
    context           Numbered context string passed to the LLM prompt.
    source_map        Dict mapping "[N]" keys to provenance entry dicts.
    answer            Raw LLM answer (may contain [N] citation markers).
    citations         List of serialised Citation dicts.

Observability
    execution_trace   Append-only log of human-readable step descriptions
                      emitted by every node.  Uses operator.add reducer.
    latency_metrics   Dict mapping node name → elapsed milliseconds.
                      Uses dict-merge reducer so each node's entry survives.
    error             Non-None if any node encountered a recoverable error.
"""

from __future__ import annotations

import operator
from typing import Annotated, Dict, List, Optional

from typing_extensions import TypedDict


def _merge_dicts(a: Dict, b: Dict) -> Dict:
    """Reducer for latency_metrics — merges two dicts, b takes priority."""
    return {**a, **b}


class RAGState(TypedDict, total=False):
    """State schema for the LangGraph Agentic RAG workflow.

    All fields are optional (``total=False``) so nodes can return partial
    updates without specifying every key.  LangGraph merges partial dicts
    into the running state using the declared reducers.
    """

    # ── Input ─────────────────────────────────────────────────────────────
    user_query: str

    # ── Planning ──────────────────────────────────────────────────────────
    retrieval_plan: str
    query_type: str
    selected_tools: List[str]

    # ── Retrieval ─────────────────────────────────────────────────────────
    query_embedding: List[float]
    vector_results: List[Dict]
    bm25_results: List[Dict]
    graph_results: List[Dict]
    fused_results: List[Dict]

    # ── Generation ────────────────────────────────────────────────────────
    context: str
    source_map: Dict[str, Dict]
    answer: str
    citations: List[Dict]

    # ── Observability (reducer fields) ────────────────────────────────────
    execution_trace: Annotated[List[str], operator.add]
    latency_metrics: Annotated[Dict[str, float], _merge_dicts]
    error: Optional[str]


# ---------------------------------------------------------------------------
# Convenience helpers
# ---------------------------------------------------------------------------

def initial_state(user_query: str) -> RAGState:
    """Return a fully-initialised RAGState for a new query.

    All list / dict fields are initialised to empty so downstream nodes
    never encounter ``KeyError`` when reading state fields set by skipped
    nodes.

    Args:
        user_query: The raw question string from the user.

    Returns:
        A :class:`RAGState` dict ready to pass to ``graph.invoke()``.
    """
    return RAGState(
        user_query=user_query,
        retrieval_plan="all",
        query_type="semantic_search",
        selected_tools=[],
        query_embedding=[],
        vector_results=[],
        bm25_results=[],
        graph_results=[],
        fused_results=[],
        context="",
        source_map={},
        answer="",
        citations=[],
        execution_trace=[],
        latency_metrics={},
        error=None,
    )
