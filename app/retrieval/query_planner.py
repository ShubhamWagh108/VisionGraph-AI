"""
app.retrieval.query_planner
===========================
Lightweight query classification engine dynamically adjusting modality weights
for weighted Reciprocal Rank Fusion (wRRF) prior to multimodal search.
"""

from __future__ import annotations

from typing import Dict
from app.utils.logger import get_logger

log = get_logger(__name__)


class QueryPlanner:
    """Classifies queries and assigns multimodal fusion weights."""

    @classmethod
    def plan_weights(cls, query: str) -> Dict[str, float]:
        """Dynamically compute modality weights based on query intent.

        Args:
            query: User search string.

        Returns:
            Dictionary mapping modality ('text', 'table', 'visual', 'lexical') -> float weight.
        """
        if not query:
            return {"text": 1.0, "table": 1.0, "visual": 1.0, "lexical": 0.8}

        q_lower = query.lower()
        weights = {"text": 1.0, "table": 1.0, "visual": 1.0, "lexical": 0.8}

        # Check visual intent
        visual_keywords = ["chart", "diagram", "image", "figure", "photo", "picture", "plot", "show me"]
        if any(w in q_lower for w in visual_keywords):
            weights["visual"] = 2.5
            weights["text"] = 0.7
            log.info("QueryPlanner: Classified as visual query -> boosting visual weight to 2.5")

        # Check table / numeric intent
        table_keywords = ["table", "grid", "csv", "excel", "revenue", "financials", "breakdown", "numbers", "statistics", "sheet"]
        if any(w in q_lower for w in table_keywords):
            weights["table"] = 2.5
            weights["text"] = 0.8
            log.info("QueryPlanner: Classified as table query -> boosting table weight to 2.5")

        return weights
