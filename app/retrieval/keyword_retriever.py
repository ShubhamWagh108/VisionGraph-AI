"""
app.retrieval.keyword_retriever
=================================
Keyword CONTAINS fallback retriever for when the vector index is absent.

Returns fixed similarity_score=0.5 so downstream code can treat both
retrieval strategies uniformly.
"""

from __future__ import annotations

from typing import Dict, List

from app.graph.graph_queries import GraphQueries
from app.utils.logger import get_logger

log = get_logger(__name__)


class KeywordRetriever:
    """Retrieves entities using case-insensitive substring matching.

    Args:
        queries: Open :class:`GraphQueries` instance.
    """

    def __init__(self, queries: GraphQueries) -> None:
        self._queries = queries

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        """Execute a keyword substring search.

        Args:
            query: Raw query string to match against name / description.
            limit: Maximum rows to return (default 10).

        Returns:
            List of result dicts; all have ``similarity_score = 0.5``.
        """
        results = self._queries.keyword_search(query, limit=limit)
        log.info(
            "KeywordRetriever: %d results for query '%s'", len(results), query
        )
        return results
