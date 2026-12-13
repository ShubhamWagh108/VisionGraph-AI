"""
app.retrieval.planner.query_plan
================================
Structured execution plan produced by the Query Planner.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class QueryPlan:
    """Represents a complete, deterministic retrieval execution strategy for an input query.

    Attributes:
        query: Raw input query string.
        query_type: Classified type of query (e.g. semantic_search, comparison, graph_reasoning).
        vector_enabled: Whether vector similarity search should execute.
        bm25_enabled: Whether BM25 lexical search should execute.
        graph_enabled: Whether multi-hop graph retrieval should execute.
        graph_required: Whether graph retrieval is strictly mandatory for answering.
        top_k_vector: Maximum number of chunks to retrieve via vector search.
        top_k_bm25: Maximum number of chunks to retrieve via BM25 search.
        graph_hops: Maximum traversal depth for graph expansion.
        graph_seed_limit: Maximum number of seed entities to launch graph traversal.
        rerank_top_n: Number of top candidates to preserve after reranking stage.
        context_budget: Token/character budget allocated for final assembled context.
        weights: Dictionary of modality relevance weights (text, table, visual, graph).
        estimated_cost: Complexity/resource cost tier ('LOW', 'MEDIUM', 'HIGH').
        cacheable: Whether the query and result can safely be cached.
        confidence: Planner classification confidence score in [0.0, 1.0].
        execution_reason: Human-readable explanation of why this plan was generated.
    """

    query: str
    query_type: str = "semantic_search"
    vector_enabled: bool = True
    bm25_enabled: bool = True
    graph_enabled: bool = False
    graph_required: bool = False
    top_k_vector: int = 10
    top_k_bm25: int = 10
    graph_hops: int = 2
    graph_seed_limit: int = 5
    rerank_top_n: int = 5
    context_budget: int = 3000
    weights: Dict[str, float] = field(
        default_factory=lambda: {
            "text_weight": 1.0,
            "table_weight": 1.0,
            "visual_weight": 1.0,
            "graph_weight": 1.0,
        }
    )
    estimated_cost: str = "LOW"
    cacheable: bool = True
    confidence: float = 0.75
    execution_reason: str = "Defaulted to standard semantic search."

    def to_dict(self) -> Dict[str, Any]:
        """Serialize QueryPlan to a JSON-compatible dictionary."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> QueryPlan:
        """Deserialize QueryPlan from a dictionary."""
        return cls(**data)
