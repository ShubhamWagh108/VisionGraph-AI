"""
app.retrieval.planner.planner
=============================
Core implementation of the QueryPlanner engine.
Executes lightweight, deterministic query analysis and returns a QueryPlan.
"""

from __future__ import annotations

import re
import time
from typing import Dict, List, Optional

from app.retrieval.planner.patterns import (
    QUERY_TYPE_PATTERNS,
    TABLE_PATTERN,
    VISUAL_PATTERN,
)
from app.retrieval.planner.query_plan import QueryPlan
from app.retrieval.planner.rules import (
    DEFAULT_FALLBACK_RULE,
    DEFAULT_RULES,
    PlannerRule,
)
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)


class QueryPlanner:
    """Production-grade, rule-based Query Planning engine.

    Analyzes input queries using fast lexical matching and configurable rules
    without invoking external LLMs or database calls (<5ms execution time).
    """

    def __init__(self, rules: Optional[List[PlannerRule]] = None) -> None:
        self.rules = rules if rules is not None else DEFAULT_RULES
        self.fallback_rule = DEFAULT_FALLBACK_RULE

    def plan(self, query: str) -> QueryPlan:
        """Produce a structured execution QueryPlan for the given query."""
        t0 = time.perf_counter()
        normalized = " ".join((query or "").strip().split())

        # 1. Evaluate primary classification rules in priority order
        matched_rule = self.fallback_rule
        for rule in self.rules:
            pattern = QUERY_TYPE_PATTERNS.get(rule.query_type)
            if pattern and pattern.search(normalized):
                matched_rule = rule
                break

        # Clone weights dict so we can adjust secondary modality boosts safely
        weights = dict(matched_rule.weights)

        # 2. Check secondary modality modifiers (e.g. visual or table terms inside comparison queries)
        if VISUAL_PATTERN.search(normalized) and matched_rule.query_type != "visual_lookup":
            weights["visual_weight"] = max(weights.get("visual_weight", 1.0), 2.0)
        if TABLE_PATTERN.search(normalized) and matched_rule.query_type != "table_lookup":
            weights["table_weight"] = max(weights.get("table_weight", 1.0), 1.5)

        # 3. Retrieve default parameters from system configuration
        cfg = get_config()
        top_k_vector = getattr(cfg, "vector_top_k", 10)
        top_k_bm25 = getattr(cfg, "bm25_top_k", 10)
        graph_hops = getattr(cfg, "graph_hop_limit", 2)
        graph_seed_limit = getattr(cfg, "graph_seed_limit", 5)
        rerank_top_n = getattr(cfg, "rerank_top_n", 5)
        context_budget = getattr(cfg, "context_budget_tokens", 3000)

        plan = QueryPlan(
            query=query,
            query_type=matched_rule.query_type,
            vector_enabled=matched_rule.vector_enabled,
            bm25_enabled=matched_rule.bm25_enabled,
            graph_enabled=matched_rule.graph_enabled,
            graph_required=matched_rule.graph_required,
            top_k_vector=top_k_vector,
            top_k_bm25=top_k_bm25,
            graph_hops=graph_hops,
            graph_seed_limit=graph_seed_limit,
            rerank_top_n=rerank_top_n,
            context_budget=context_budget,
            weights=weights,
            estimated_cost=matched_rule.estimated_cost,
            cacheable=matched_rule.cacheable,
            confidence=matched_rule.confidence,
            execution_reason=matched_rule.reason,
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # Structured observability logging required by specification
        log.info(
            "Planner | Query Type: %s | Graph: %s | Vector: %s | BM25: %s | Estimated Cost: %s | Reason: %s (%.2f ms)",
            plan.query_type,
            "enabled" if plan.graph_enabled else "disabled",
            "enabled" if plan.vector_enabled else "disabled",
            "enabled" if plan.bm25_enabled else "disabled",
            plan.estimated_cost,
            plan.execution_reason,
            elapsed_ms,
        )

        return plan
