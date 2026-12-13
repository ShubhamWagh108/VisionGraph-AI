"""
app.retrieval.planner.rules
===========================
Configurable rule engine definitions for the Query Planner.
Maps identified intents and modalities to concrete execution parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class PlannerRule:
    """Configurable rule associating a query type with its retrieval strategy."""

    name: str
    query_type: str
    vector_enabled: bool
    bm25_enabled: bool
    graph_enabled: bool
    graph_required: bool
    weights: Dict[str, float]
    estimated_cost: str
    cacheable: bool
    confidence: float
    reason: str


# Configurable rule registry (evaluated in priority order)
DEFAULT_RULES: List[PlannerRule] = [
    PlannerRule(
        name="comparison_rule",
        query_type="comparison",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=True,
        graph_required=False,
        weights={"text_weight": 1.0, "table_weight": 1.2, "visual_weight": 1.0, "graph_weight": 1.5},
        estimated_cost="HIGH",
        cacheable=True,
        confidence=0.95,
        reason="Detected comparison intent across entities or concepts.",
    ),
    PlannerRule(
        name="summarization_rule",
        query_type="summarization",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=False,
        graph_required=False,
        weights={"text_weight": 1.5, "table_weight": 0.8, "visual_weight": 0.5, "graph_weight": 0.0},
        estimated_cost="MEDIUM",
        cacheable=True,
        confidence=0.95,
        reason="Detected document or topic summarization request.",
    ),
    PlannerRule(
        name="graph_reasoning_rule",
        query_type="graph_reasoning",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=True,
        graph_required=True,
        weights={"text_weight": 1.0, "table_weight": 0.8, "visual_weight": 0.5, "graph_weight": 2.0},
        estimated_cost="HIGH",
        cacheable=True,
        confidence=0.92,
        reason="Detected multi-hop relationship or network reasoning intent.",
    ),
    PlannerRule(
        name="visual_lookup_rule",
        query_type="visual_lookup",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=False,
        graph_required=False,
        weights={"text_weight": 0.8, "table_weight": 1.0, "visual_weight": 2.0, "graph_weight": 0.0},
        estimated_cost="MEDIUM",
        cacheable=True,
        confidence=0.90,
        reason="Detected request targeting visual chart or diagram contents.",
    ),
    PlannerRule(
        name="table_lookup_rule",
        query_type="table_lookup",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=False,
        graph_required=False,
        weights={"text_weight": 0.8, "table_weight": 1.8, "visual_weight": 1.0, "graph_weight": 0.0},
        estimated_cost="MEDIUM",
        cacheable=True,
        confidence=0.90,
        reason="Detected request targeting tabular data or structured numbers.",
    ),
    PlannerRule(
        name="analytical_rule",
        query_type="analytical",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=True,
        graph_required=False,
        weights={"text_weight": 1.0, "table_weight": 1.5, "visual_weight": 1.2, "graph_weight": 1.2},
        estimated_cost="HIGH",
        cacheable=True,
        confidence=0.88,
        reason="Detected analytical investigation targeting quantitative metrics or trends.",
    ),
    PlannerRule(
        name="entity_lookup_rule",
        query_type="entity_lookup",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=True,
        graph_required=False,
        weights={"text_weight": 1.2, "table_weight": 0.8, "visual_weight": 0.8, "graph_weight": 1.5},
        estimated_cost="MEDIUM",
        cacheable=True,
        confidence=0.88,
        reason="Detected direct entity definition or property lookup.",
    ),
    PlannerRule(
        name="exploratory_rule",
        query_type="exploratory",
        vector_enabled=True,
        bm25_enabled=True,
        graph_enabled=True,
        graph_required=False,
        weights={"text_weight": 1.2, "table_weight": 1.0, "visual_weight": 1.0, "graph_weight": 1.2},
        estimated_cost="MEDIUM",
        cacheable=True,
        confidence=0.82,
        reason="Detected open-ended exploratory discovery request.",
    ),
    PlannerRule(
        name="keyword_search_rule",
        query_type="keyword_search",
        vector_enabled=False,
        bm25_enabled=True,
        graph_enabled=False,
        graph_required=False,
        weights={"text_weight": 1.5, "table_weight": 1.0, "visual_weight": 0.5, "graph_weight": 0.0},
        estimated_cost="LOW",
        cacheable=True,
        confidence=0.85,
        reason="Detected technical identifier, code, or exact token search.",
    ),
]

DEFAULT_FALLBACK_RULE: PlannerRule = PlannerRule(
    name="semantic_search_default",
    query_type="semantic_search",
    vector_enabled=True,
    bm25_enabled=True,
    graph_enabled=False,
    graph_required=False,
    weights={"text_weight": 1.2, "table_weight": 1.0, "visual_weight": 1.0, "graph_weight": 0.5},
    estimated_cost="LOW",
    cacheable=True,
    confidence=0.75,
    reason="Defaulted to standard hybrid semantic and lexical search.",
)
