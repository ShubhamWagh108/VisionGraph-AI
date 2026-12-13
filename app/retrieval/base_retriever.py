"""
app.retrieval.base_retriever
==============================
Abstract base class that every retriever in the hybrid pipeline must implement.

Defining a common interface achieves three goals:
  1. Each retriever is independently testable via the ABC contract.
  2. FusionRetriever can accept any retriever without knowing its internals.
  3. Future LangGraph Tool wrapping needs only to target ``BaseRetriever``.

LangGraph extension point
-------------------------
To convert any retriever into a LangGraph Tool, subclass ``BaseRetriever``
and decorate ``search()`` with ``@tool`` from ``langchain_core.tools``.
The signature is already compatible::

    # LANGGRAPH_HOOK: wrap search() as a LangGraph ToolNode input
    # @tool
    # def vector_search_tool(query: str, top_k: int = 10) -> List[dict]:
    #     return [dataclasses.asdict(r) for r in retriever.search(query, top_k)]
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Union

from app.models.retrieval_result import GraphResult, RetrievalResult


class BaseRetriever(ABC):
    """Contract that all retrieval components must satisfy.

    Subclasses must implement:
      - ``search()``        — execute the retrieval and return results
      - ``is_available()``  — whether the underlying resource is ready
      - ``retriever_name``  — stable string identifier for observability
    """

    @abstractmethod
    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Union[RetrievalResult, GraphResult]]:
        """Execute retrieval and return ranked results.

        Args:
            query:  Raw user query string.
            top_k:  Maximum number of results to return.

        Returns:
            Ordered list of :class:`RetrievalResult` (or subclass) objects,
            highest relevance first.
        """

    @abstractmethod
    def is_available(self) -> bool:
        """Return True when the retriever's backing resource is ready.

        Examples:
            - VectorRetriever  → Neo4j vector index is ONLINE
            - BM25Retriever    → in-memory index has been built
            - GraphRetriever   → Neo4j connection is live
        """

    @property
    @abstractmethod
    def retriever_name(self) -> str:
        """Stable lower-case identifier used in observability logs.

        Must be unique across all registered retrievers so that fusion
        result ``retrieval_sources`` lists are meaningful.
        """
