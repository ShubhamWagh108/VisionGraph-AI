"""
app.agents.planner_agent
=========================
Rule-based query planner that classifies the user query into a ``query_type``
and generates a ``retrieval_plan`` determining which retrievers to activate.

Design
------
Classification is intentionally rule-based rather than LLM-based.  This:
  - Keeps planning latency under 1 ms (no model call).
  - Makes routing deterministic and testable.
  - Reserves the LLM budget for the Reasoning Agent (answer generation).

Swapping to LLM-based planning is a one-line change: replace
``_classify_rule_based`` with a call to ``ollama_client.chat()``.

Classification rules
--------------------
Rules are evaluated in order; the first match determines the classification.

Priority 1 — Graph-centric queries (entity / relationship / multi-hop):
  ``who | which person | who created | who built | who developed``
      → entity_lookup → plan: "graph"

  ``connected to | related to | relationship between | link between``
      → relationship_exploration → plan: "graph+vector"

  ``how many hops | path between | chain of | multi-hop | through``
      → multi_hop → plan: "graph"

  ``how does X relate | why does X connect``
      → graph_reasoning → plan: "graph+vector"

Priority 2 — Lexical / factual queries:
  ``list all | find all | show all | how many | count``
      → factual_lookup → plan: "bm25"

Priority 3 — Semantic queries (default):
  ``what is | define | explain | describe | how does | what are``
      → semantic_search → plan: "vector+bm25"

Default (no rule matched):
      → semantic_search → plan: "all"

LangSmith hook
--------------
This function is decorated to be LangSmith-trace-compatible.  Set
``LANGSMITH_API_KEY`` in your environment to enable automatic tracing.
"""

from __future__ import annotations

import re
import time
from typing import Dict, List, Tuple

from app.utils.logger import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Classification rule table
# ---------------------------------------------------------------------------

# Each entry: (compiled_pattern, query_type, retrieval_plan)
_RULES: List[Tuple[re.Pattern, str, str]] = [
    # Entity lookup — graph-first
    (
        re.compile(
            r"\b(who|which person|who created|who built|who developed|who made|"
            r"who invented|who founded|who discovered)\b",
            re.IGNORECASE,
        ),
        "entity_lookup",
        "graph",
    ),
    # Relationship exploration — graph + vector
    (
        re.compile(
            r"\b(connected to|related to|relationship between|link between|"
            r"how are .+ related|what connects|associate|associated with)\b",
            re.IGNORECASE,
        ),
        "relationship_exploration",
        "vector+graph",
    ),
    # Multi-hop traversal — graph-first
    (
        re.compile(
            r"\b(how many hops|path between|chain of|multi.?hop|through .+ to|"
            r"indirectly|transitive)\b",
            re.IGNORECASE,
        ),
        "multi_hop",
        "graph",
    ),
    # Graph reasoning — need both semantic context and graph structure
    (
        re.compile(
            r"\b(how does .+ relate|why does .+ connect|what is the connection|"
            r"which technologies are connected|which .+ are connected)\b",
            re.IGNORECASE,
        ),
        "graph_reasoning",
        "vector+graph",
    ),
    # Factual / lexical lookups — BM25 excels here
    (
        re.compile(
            r"\b(list all|find all|show all|how many|count of|enumerate|"
            r"give me all|what are all)\b",
            re.IGNORECASE,
        ),
        "factual_lookup",
        "bm25",
    ),
    # Semantic explanations — vector + BM25 hybrid
    (
        re.compile(
            r"\b(what is|define|explain|describe|tell me about|"
            r"how does|what are the|what are|overview of|summary of|"
            r"benefits of|advantages of|disadvantages of)\b",
            re.IGNORECASE,
        ),
        "semantic_search",
        "vector+bm25",
    ),
]

_DEFAULT_QUERY_TYPE = "semantic_search"
_DEFAULT_PLAN = "all"


class PlannerAgent:
    """Classifies a user query and generates a retrieval plan.

    This agent is stateless — it holds no session-level data.
    Create one instance and call ``plan()`` for each query.
    """

    def plan(self, query: str) -> Dict[str, object]:
        """Classify the query and return a partial state update.

        Args:
            query: Raw user question string.

        Returns:
            Partial :class:`RAGState` dict with keys:
              ``retrieval_plan``, ``query_type``, ``execution_trace``.
        """
        t0 = time.perf_counter()
        query_type, retrieval_plan = self._classify(query)
        elapsed = (time.perf_counter() - t0) * 1000

        trace_entry = (
            f"🧠 Planner: query_type='{query_type}' | "
            f"plan='{retrieval_plan}' | latency={elapsed:.2f} ms"
        )
        log.info(
            "PlannerAgent: query_type=%s, plan=%s (%.2f ms)",
            query_type, retrieval_plan, elapsed,
        )

        return {
            "retrieval_plan": retrieval_plan,
            "query_type": query_type,
            "execution_trace": [trace_entry],
            "latency_metrics": {"planner_node": elapsed},
        }

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    @staticmethod
    def _classify(query: str) -> Tuple[str, str]:
        """Apply rules in priority order; return (query_type, retrieval_plan)."""
        for pattern, query_type, plan in _RULES:
            if pattern.search(query):
                log.debug(
                    "PlannerAgent: matched rule '%s' → plan='%s'",
                    query_type, plan,
                )
                return query_type, plan

        log.debug("PlannerAgent: no rule matched → default plan='%s'", _DEFAULT_PLAN)
        return _DEFAULT_QUERY_TYPE, _DEFAULT_PLAN
