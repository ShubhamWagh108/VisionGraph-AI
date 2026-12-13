"""
app.agents.routing_agent
=========================
Translates the ``retrieval_plan`` produced by ``PlannerAgent`` into a concrete
list of retriever names (``selected_tools``) and provides the LangGraph
**conditional edge function** that dynamically routes the graph to the correct
retrieval nodes.

Retrieval plan → selected_tools mapping
----------------------------------------
  "vector"        → ["vector"]
  "bm25"          → ["bm25"]
  "graph"         → ["graph"]
  "vector+bm25"   → ["vector", "bm25"]
  "vector+graph"  → ["vector", "graph"]
  "bm25+graph"    → ["bm25", "graph"]
  "all"           → ["vector", "bm25", "graph"]

Dynamic routing in LangGraph
-----------------------------
LangGraph's ``Send`` primitive allows a single node to dispatch to *multiple*
next nodes dynamically — even with different state payloads.  ``route_retrievers``
returns a ``List[Send]``, one per selected tool, so the graph fans out to
exactly the retrievers the planner chose.

This is the standard pattern for dynamic tool dispatch in LangGraph and avoids
pre-wiring a separate edge for every possible tool combination.
"""

from __future__ import annotations

import time
from typing import Dict, List, Union

from app.utils.logger import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Plan → tools mapping
# ---------------------------------------------------------------------------

_PLAN_TO_TOOLS: Dict[str, List[str]] = {
    "vector":       ["vector"],
    "bm25":         ["bm25"],
    "graph":        ["graph"],
    "vector+bm25":  ["vector", "bm25"],
    "vector+graph": ["vector", "graph"],
    "bm25+graph":   ["bm25", "graph"],
    "all":          ["vector", "bm25", "graph"],
}

# Default if plan string is not found
_DEFAULT_TOOLS = ["vector", "bm25", "graph"]


class RoutingAgent:
    """Translates a retrieval plan into a list of selected tool names.

    Stateless — create once and call ``route()`` for each state.
    """

    def route(self, state: Dict) -> Dict:
        """Read ``retrieval_plan`` from state and return ``selected_tools``.

        Args:
            state: Current :class:`RAGState` dict.

        Returns:
            Partial state update with ``selected_tools``, ``execution_trace``,
            and ``latency_metrics``.
        """
        t0 = time.perf_counter()
        plan = state.get("retrieval_plan", "all")
        tools = _PLAN_TO_TOOLS.get(plan, _DEFAULT_TOOLS)
        elapsed = (time.perf_counter() - t0) * 1000

        trace_entry = (
            f"[Router]: plan='{plan}' -> tools={tools} | "
            f"latency={elapsed:.2f} ms"
        )
        log.info(
            "RoutingAgent: plan='%s' -> tools=%s (%.2f ms)",
            plan, tools, elapsed,
        )

        return {
            "selected_tools": tools,
            "execution_trace": [trace_entry],
            "latency_metrics": {"routing_node": elapsed},
        }

    @staticmethod
    def get_tools_for_plan(plan: str) -> List[str]:
        """Pure function — map a plan string to tools without state.

        Useful for unit testing without constructing full state dicts.
        """
        return _PLAN_TO_TOOLS.get(plan, _DEFAULT_TOOLS)


# ---------------------------------------------------------------------------
# LangGraph conditional edge function
# ---------------------------------------------------------------------------

def route_to_retrievers(state: Dict) -> List[str]:
    """LangGraph conditional edge function returning next node names.

    Called by ``StateGraph.add_conditional_edges()`` after ``routing_node``.
    Returns the list of retrieval node names to activate based on
    ``selected_tools`` in state.

    Args:
        state: Current :class:`RAGState` dict after routing_node ran.

    Returns:
        List of node name strings (e.g. ``["vector_node", "bm25_node"]``).
    """
    tools = state.get("selected_tools", ["vector", "bm25", "graph"])
    node_names = [f"{tool}_node" for tool in tools]
    log.debug("route_to_retrievers: dispatching to %s", node_names)
    return node_names
