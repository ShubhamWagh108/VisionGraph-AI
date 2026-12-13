"""
app.retrieval.graph_retriever
==============================
Dedicated multi-hop graph traversal retriever, extracted from the original
monolithic ``RetrievalService``.

Responsibilities
----------------
* Accept a list of *seed entity names* from the vector/BM25 pass.
* Execute configurable multi-hop Cypher traversal via ``GraphQueries``.
* Return :class:`GraphResult` objects with entity_path, relationship_path,
  and a hop-distance-decayed ``graph_score``.

Scoring
-------
Graph relevance decays with distance:

    graph_score = 1.0 / hop_distance

So:  hop 1 → 1.0,  hop 2 → 0.5,  hop 3 → 0.333, …

This keeps nearby neighbours highly ranked while still including distant
context.  FusionRetriever normalises all scores together so the absolute
values matter less than their relative ordering.

Path tracking
-------------
``entity_path`` contains the ordered chain of entity names from seed to the
matched node.  ``relationship_path`` contains the relationship descriptions
along that chain (length = len(entity_path) − 1).  These are surfaced in
the citation UI under "Reasoning Path".

LangGraph extension point
-------------------------
``GraphRetriever.search()`` can be exposed as a LangGraph Tool by wrapping it
as a ``@tool`` function that accepts a JSON-serialisable list of seed names::

    # LANGGRAPH_HOOK:
    # @tool
    # def graph_traversal_tool(seed_entities: List[str], hops: int = 2) -> List[dict]:
    #     return [dataclasses.asdict(r) for r in graph_retriever.search_from_seeds(seeds, hops)]
"""

from __future__ import annotations

import time
from typing import List, Optional

from app.graph.graph_queries import GraphQueries
from app.models.retrieval_result import GraphResult
from app.retrieval.base_retriever import BaseRetriever
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class GraphRetriever(BaseRetriever):
    """Multi-hop graph traversal retriever.

    Unlike VectorRetriever and BM25Retriever, GraphRetriever is not
    called with a raw query string — it takes the *seed entities* from
    the first-pass retrievers and expands outward.

    ``search()`` provides a query-string interface for ABC compliance, but
    the primary interface is :meth:`search_from_seeds`.

    Args:
        queries:    Open :class:`GraphQueries` instance.
        hop_limit:  Maximum traversal depth.  Defaults to ``config.graph_hop_limit``.
        result_limit: Maximum total results returned per seed.
                    Defaults to 20.
    """

    def __init__(
        self,
        queries: GraphQueries,
        hop_limit: Optional[int] = None,
        result_limit: int = 20,
    ) -> None:
        self._queries = queries
        self._hop_limit = hop_limit if hop_limit is not None else _cfg.graph_hop_limit
        self._result_limit = result_limit

    # ------------------------------------------------------------------
    # BaseRetriever contract
    # ------------------------------------------------------------------

    @property
    def retriever_name(self) -> str:
        return "graph"

    def is_available(self) -> bool:
        """Always True — graph traversal only requires a live Neo4j connection."""
        try:
            # Lightweight connectivity check via a no-op query
            with self._queries._mgr.driver.session() as session:
                session.run("RETURN 1")
            return True
        except Exception:
            return False

    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[GraphResult]:
        """ABC-compliant search using *query* directly as the seed entity name.

        For the full multi-seed interface see :meth:`search_from_seeds`.

        Args:
            query:  Entity name used as the traversal seed.
            top_k:  Maximum results (passed through to :meth:`search_from_seeds`).

        Returns:
            List of :class:`GraphResult` objects.
        """
        return self.search_from_seeds(
            seed_entities=[query],
            hops=self._hop_limit,
            limit=top_k,
        )

    # ------------------------------------------------------------------
    # Primary interface
    # ------------------------------------------------------------------

    def search_from_seeds(
        self,
        seed_entities: List[str],
        hops: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[GraphResult]:
        """Traverse the knowledge graph outward from a list of seed entities.

        For each seed, executes a multi-hop Cypher traversal and converts
        the raw rows into :class:`GraphResult` dataclasses with hop-decayed
        scores and full path metadata.

        Args:
            seed_entities: Entity names from the first-pass retrievers.
            hops:          Traversal depth; defaults to ``config.graph_hop_limit``.
            limit:         Max results per seed; defaults to ``_result_limit``.

        Returns:
            Combined, deduplicated list of :class:`GraphResult` objects across
            all seeds, sorted by ``graph_score`` descending.
        """
        if not seed_entities:
            log.info("GraphRetriever: 0 seeds provided (skipping traversal)")
            return []

        hops = hops if hops is not None else self._hop_limit
        limit = limit if limit is not None else self._result_limit

        t0 = time.perf_counter()
        seen: set[str] = set()
        all_results: List[GraphResult] = []

        for seed in seed_entities:
            log.debug("GraphRetriever: expanding from seed '%s' (%d hops)", seed, hops)
            raw_rows = self._queries.find_related_entities(
                seed, hops=hops, limit=limit
            )

            for row in raw_rows:
                entity_name = row.get("name", "")
                if not entity_name or entity_name.lower() in seen:
                    continue
                seen.add(entity_name.lower())

                path_descriptions: List[str] = row.get("path_descriptions") or []
                # Derive approximate hop distance from the number of
                # relationship descriptions in the path.
                hop_distance = max(1, len(path_descriptions))
                graph_score = 1.0 / hop_distance

                all_results.append(
                    GraphResult(
                        entity=entity_name,
                        description=row.get("description", ""),
                        source_doc=row.get("source", ""),
                        source_chunk=row.get("chunk", ""),
                        entity_type="",  # not returned by find_related_entities
                        graph_score=graph_score,
                        entity_path=[seed, entity_name],
                        relationship_path=path_descriptions,
                        hop_distance=hop_distance,
                        seed_entity=seed,
                    )
                )

        # Sort by graph_score descending so the caller gets the best hits first
        all_results.sort(key=lambda r: r.graph_score, reverse=True)

        elapsed = (time.perf_counter() - t0) * 1000
        for r in all_results:
            r.latency_ms = elapsed

        log.info(
            "GraphRetriever: %d results from %d seeds (hops=%d, latency=%.1f ms)",
            len(all_results), len(seed_entities), hops, elapsed,
        )
        return all_results
