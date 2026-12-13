"""
app.retrieval.retrieval_service
=================================
Orchestrates the full hybrid retrieval pipeline:

  1. Embed the query (VectorRetriever path).
  2. Run Vector search (semantic ANN via Neo4j).
  3. Run BM25 search (lexical, in-memory corpus).
  4. Run Graph traversal from top-K seed entities.
  5. Fuse all results via Reciprocal Rank Fusion (RRF).
  6. Build a numbered ``source_map`` with provenance for citation generation.

Return contract
---------------
``retrieve()`` returns the same ``(source_map, reasoning_trace)`` tuple as
the original implementation so ``main.py`` and ``CitationVerifier`` require
**zero changes**.

Backward compatibility
----------------------
``build_context_text()`` is preserved as a static method with the same
signature and behaviour.

LangGraph extension points
--------------------------
The pipeline is structured so that each step can be extracted into a
LangGraph node with minimal refactoring::

    # LANGGRAPH_HOOK: State schema for the retrieval subgraph
    # class HybridRetrievalState(TypedDict):
    #     query: str
    #     query_embedding: List[float]
    #     vector_results: List[RetrievalResult]
    #     bm25_results:   List[RetrievalResult]
    #     graph_results:  List[GraphResult]
    #     fusion_results: List[FusionResult]
    #     source_map:     Dict[str, Dict]
    #     reasoning_trace: List[str]

    # LANGGRAPH_HOOK: Node functions would be:
    #   embed_node      → _embed_query()
    #   vector_node     → _run_vector()
    #   bm25_node       → _run_bm25()
    #   graph_node      → _run_graph()
    #   fusion_node     → _run_fusion()
    #   context_node    → _build_source_map()
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

from app.embeddings.embedder import Embedder
from app.graph.graph_enrichment_service import GraphEnrichmentService
from app.graph.graph_queries import GraphQueries
from app.graph.lazy_graph_builder import LazyGraphBuilder
from app.models.retrieval_result import FusionResult, GraphResult, RetrievalResult
from app.retrieval.bm25_retriever import BM25Retriever
from app.retrieval.fusion_retriever import FusionRetriever
from app.retrieval.graph_retriever import GraphRetriever
from app.retrieval.keyword_retriever import KeywordRetriever
from app.retrieval.planner import QueryPlanner
from app.retrieval.vector_retriever import VectorRetriever
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class RetrievalService:
    """Orchestrates the hybrid retrieval pipeline for a user query.

    Args:
        queries:  Open :class:`GraphQueries` instance shared by all retrievers.
        embedder: Shared :class:`Embedder` for query embedding.
    """

    def __init__(self, queries: GraphQueries, embedder: Embedder) -> None:
        self._queries = queries
        self._embedder = embedder

        # ── Query Planning layer ─────────────────────────────────────────
        self._planner = QueryPlanner()

        # ── Graph Enrichment Orchestration ───────────────────────────────
        self._enrichment = GraphEnrichmentService()
        self._lazy_builder = LazyGraphBuilder(extractor=self._enrichment._extractor, pipeline=self._enrichment._pipeline)

        # ── Individual retrievers ────────────────────────────────────────
        self._vector = VectorRetriever(queries)
        self._bm25 = BM25Retriever(queries)
        self._graph = GraphRetriever(queries)
        self._keyword = KeywordRetriever(queries)   # kept for legacy access

        # ── Enterprise Multimodal Retriever ──────────────────────────────
        from app.retrieval.backend.neo4j_store import Neo4jVectorStore
        from app.retrieval.multimodal_retriever import MultimodalRetriever
        driver = getattr(getattr(queries, "_mgr", None), "driver", None)
        self._multimodal = MultimodalRetriever(Neo4jVectorStore(driver))

        # ── Fusion layer ─────────────────────────────────────────────────
        self._fusion = FusionRetriever()

        # Build BM25 index lazily; it will auto-build on first search() call
        # if not pre-built here.
        log.info("RetrievalService: initialised (BM25 index will build lazily)")

    # ------------------------------------------------------------------
    # Public API — primary entry point
    # ------------------------------------------------------------------

    def retrieve(
        self,
        query: str,
        seed_limit: Optional[int] = None,
        hop_limit: Optional[int] = None,
    ) -> Tuple[Dict[str, Dict], List[str]]:
        """Run the full hybrid retrieval pipeline and return a source map + trace.

        This method preserves the original return signature so all existing
        callers (``main.py``, ``CitationVerifier``) work without modification.

        Args:
            query:      Raw user query string.
            seed_limit: Number of top-ranked entities to use as graph seeds.
                        Defaults to ``config.graph_seed_limit``.
            hop_limit:  Graph traversal depth.
                        Defaults to ``config.graph_hop_limit``.

        Returns:
            Tuple of:
              - ``source_map``: dict mapping ``"[N]"`` keys to provenance dicts
                (document, text, entity, similarity_score, retrieval_source,
                entity_path, relationship_path).
              - ``reasoning_trace``: ordered list of human-readable step descriptions.

        # LANGGRAPH_HOOK: This method becomes the entry-point node of the
        # retrieval subgraph.  Split at each labelled step below.
        """
        seed_limit = seed_limit if seed_limit is not None else _cfg.graph_seed_limit
        hop_limit = hop_limit if hop_limit is not None else _cfg.graph_hop_limit
        reasoning_trace: List[str] = []
        pipeline_t0 = time.perf_counter()

        # ── Step 0: Query Planning ───────────────────────────────────────
        plan = self._planner.plan(query)
        vec_status = "ON" if plan.vector_enabled else "OFF"
        bm25_status = "ON" if plan.bm25_enabled else "OFF"
        graph_status = "ON" if plan.graph_enabled else "OFF"

        reasoning_trace.append(
            f"🧠 Planner\n"
            f"Query Type: {plan.query_type}\n\n"
            f"Vector: {vec_status}\n\n"
            f"BM25: {bm25_status}\n\n"
            f"Graph: {graph_status}\n\n"
            f"Cost: {plan.estimated_cost}\n\n"
            f"Reason:\n{plan.execution_reason}"
        )

        # ── Step 1: Embed the query ──────────────────────────────────────
        # LANGGRAPH_HOOK: embed_node
        reasoning_trace.append(f"🔍 Searching knowledge graph for: '{query}'")
        vector_results = []
        if plan.vector_enabled:
            query_embedding = self._embedder.embed_text(query)
            reasoning_trace.append(
                f"🧮 Query embedding computed "
                f"({_cfg.embedding_model}, {_cfg.embedding_dim}-dim)"
            )

            # ── Step 2: Vector search ────────────────────────────────────────
            # LANGGRAPH_HOOK: vector_node
            vector_results = self._run_vector(query_embedding, reasoning_trace, query=query)
        else:
            reasoning_trace.append("⚡ Vector retrieval: disabled by planner — skipped")

        # ── Step 3: BM25 search ──────────────────────────────────────────
        # LANGGRAPH_HOOK: bm25_node
        bm25_results = []
        if plan.bm25_enabled:
            bm25_results = self._run_bm25(query, reasoning_trace)
        else:
            reasoning_trace.append("🔍 BM25 retrieval: disabled by planner — skipped")

        # ── Step 4: Graph traversal ──────────────────────────────────────
        # LANGGRAPH_HOOK: graph_node
        graph_results = []
        if plan.graph_enabled:
            # Step 4a: Graph Enrichment Orchestrator
            top_chunks = vector_results + bm25_results
            if top_chunks:
                self._enrichment.enrich_chunks(top_chunks, trace=reasoning_trace)

            # Derive seeds from the union of vector + BM25 top results
            seed_entities = self._derive_seeds(
                vector_results, bm25_results, limit=seed_limit
            )
            graph_results = self._run_graph(
                seed_entities, hop_limit, reasoning_trace
            )
        else:
            reasoning_trace.append("🔗 Graph retrieval: disabled by planner — skipped")

        # ── Step 5: Fusion ───────────────────────────────────────────────
        # LANGGRAPH_HOOK: fusion_node
        fused = self._run_fusion(
            vector_results, bm25_results, graph_results, reasoning_trace
        )

        if not fused:
            reasoning_trace.append("❌ No matching entities found in the knowledge graph.")
            return {}, reasoning_trace

        # ── Step 6: Build the numbered source map ────────────────────────
        # LANGGRAPH_HOOK: context_node
        source_map = self._build_source_map(fused, reasoning_trace)

        pipeline_elapsed = (time.perf_counter() - pipeline_t0) * 1000
        reasoning_trace.append(
            f"📝 Built context from {len(source_map)} sources "
            f"(total pipeline latency: {pipeline_elapsed:.0f} ms)"
        )
        log.info(
            "RetrievalService.retrieve(): %d fused context entries (%.0f ms)",
            len(source_map), pipeline_elapsed,
        )
        return source_map, reasoning_trace

    # ------------------------------------------------------------------
    # Public API — BM25 index management
    # ------------------------------------------------------------------

    def warm_bm25_index(self) -> int:
        """Explicitly build (or rebuild) the BM25 index from Neo4j.

        Call this after document ingestion to ensure the BM25 index reflects
        newly added entities.

        Returns:
            Number of documents indexed.
        """
        count = self._bm25.build_index()
        log.info("RetrievalService: BM25 index warmed with %d documents", count)
        return count

    # ------------------------------------------------------------------
    # Static helpers (preserved for backward compatibility)
    # ------------------------------------------------------------------

    @staticmethod
    def build_context_text(source_map: Dict[str, Dict]) -> str:
        """Render the source map as a rich, numbered context string for the LLM prompt.

        Each entry includes the full chunk text, source document, and any page /
        section metadata available, so the LLM receives actual passage content
        rather than just entity titles.

        Format per entry::

            [1]
            Document: Resume.pdf | Source: vector, bm25
            Content:
            <full chunk text>

        Args:
            source_map: Dict mapping ``"[N]"`` keys to provenance dicts with
                        keys: document, text, entity, description,
                        similarity_score, retrieval_source.

        Returns:
            Multi-line string ready to be injected into the LLM system prompt.
        """
        blocks: List[str] = []
        for key, meta in source_map.items():
            # Prefer full chunk text; fall back to entity description
            content = (meta.get("text") or "").strip()
            if not content:
                content = (meta.get("description") or "").strip()
            if not content:
                content = f"Entity: {meta.get('entity', 'Unknown')}"

            doc = meta.get("document", "Unknown document")
            retrieval_src = meta.get("retrieval_source", "")

            header_parts = [f"Document: {doc}"]
            if retrieval_src:
                header_parts.append(f"Source: {retrieval_src}")

            block = (
                f"{key}\n"
                f"{' | '.join(header_parts)}\n"
                f"Content:\n{content}"
            )
            blocks.append(block)

        return "\n\n---\n\n".join(blocks)

    # ------------------------------------------------------------------
    # Private pipeline steps
    # ------------------------------------------------------------------

    def _run_vector(
        self,
        query_embedding: List[float],
        trace: List[str],
        query: str = "",
    ) -> List[RetrievalResult]:
        """Step 2 — Execute vector ANN search."""
        results: List[RetrievalResult] = []
        if self._vector.is_available():
            trace.append(
                f"🗂️ Vector search via index '{_cfg.vector_index_name}'"
            )
            results = self._vector.search_by_embedding(
                query_embedding, top_k=_cfg.vector_top_k
            )
            trace.append(
                f"  ✅ Vector: {len(results)} results "
                f"(top score: {results[0].score:.3f})"
                if results else "  ✅ Vector: 0 results"
            )
        else:
            trace.append(
                "⚠️  Vector index not found — vector retriever skipped. "
                "Go to **View Graph → Setup Vector Index** to enable it."
            )

        # Incorporate Multimodal Retrieval results
        if query and hasattr(self, "_multimodal"):
            try:
                mm_hits = self._multimodal.search(query, top_k=_cfg.vector_top_k)
                if mm_hits:
                    trace.append(f"  🌟 Multimodal wRRF search retrieved {len(mm_hits)} items across tables/visuals/text")
                    for hit in mm_hits:
                        results.append(
                            RetrievalResult(
                                entity=hit.entity,
                                description=hit.description,
                                source_doc=hit.source_doc,
                                source_chunk=hit.source_chunk,
                                entity_type=hit.entity_type,
                                score=hit.confidence_score,
                                retriever_name="multimodal_vector",
                            )
                        )
            except Exception as e:
                log.warning("Multimodal search encounter error: %s", e)

        return results

    def _run_bm25(
        self,
        query: str,
        trace: List[str],
    ) -> List[RetrievalResult]:
        """Step 3 — Execute BM25 lexical search."""
        results = self._bm25.search(query, top_k=_cfg.bm25_top_k)
        source_label = (
            "BM25 (keyword_fallback)"
            if results and results[0].retriever_name == "keyword_fallback"
            else "BM25"
        )
        trace.append(
            f"📖 {source_label} lexical search: {len(results)} results"
            + (f" (top score: {results[0].score:.3f})" if results else "")
        )
        return results

    def _run_graph(
        self,
        seed_entities: List[str],
        hop_limit: int,
        trace: List[str],
    ) -> List[GraphResult]:
        """Step 4 — Execute multi-hop graph traversal from seed entities."""
        if not seed_entities:
            trace.append("🔗 Graph retrieval: no seeds available — skipped")
            return []

        results = self._graph.search_from_seeds(seed_entities, hops=hop_limit)
        trace.append(
            f"GraphRetriever\n"
            f"Seed Entities: {len(seed_entities)}\n"
            f"Traversal: {hop_limit} hops\n"
            f"Returned: {len(results)} entities"
        )
        for r in results[:3]:
            trace.append(
                f"  → {r.entity} "
                f"(seed: {r.seed_entity}, hops: {r.hop_distance}, "
                f"score: {r.graph_score:.3f})"
            )
        return results

    def _run_fusion(
        self,
        vector_results: List[RetrievalResult],
        bm25_results: List[RetrievalResult],
        graph_results: List[GraphResult],
        trace: List[str],
    ) -> List[FusionResult]:
        """Step 5 — Merge all retriever outputs via RRF."""
        trace.append(
            f"⚡ RRF Fusion: merging {len(vector_results)} vector + "
            f"{len(bm25_results)} BM25 + {len(graph_results)} graph results "
            f"(k={_cfg.rrf_k})"
        )
        fused = self._fusion.fuse(vector_results, bm25_results, graph_results)

        multi_source = sum(1 for r in fused if len(r.retrieval_sources) > 1)
        trace.append(
            f"  ✅ Fusion: {len(fused)} unique entities "
            f"({multi_source} appear in multiple retrievers)"
        )
        for r in fused[:3]:
            trace.append(
                f"  🎯 [{r.final_rank}] {r.entity} — "
                f"confidence: {r.confidence_score:.3f} | "
                f"sources: {', '.join(r.retrieval_sources)}"
            )
        return fused

    @staticmethod
    def _derive_seeds(
        vector_results: List[RetrievalResult],
        bm25_results: List[RetrievalResult],
        limit: int,
    ) -> List[str]:
        """Collect unique top-ranked entity names to use as graph seeds.

        Prioritises entities that appear in both vector and BM25 results,
        then fills from vector, then BM25.
        """
        seen: set[str] = set()
        seeds: List[str] = []

        # Union with deduplication, vector-first
        for r in (*vector_results, *bm25_results):
            name = r.entity
            if name and name.lower() not in seen:
                seen.add(name.lower())
                seeds.append(name)
            if len(seeds) >= limit:
                break

        return seeds

    @staticmethod
    def _build_source_map(
        fused: List[FusionResult],
        trace: List[str],
    ) -> Dict[str, Dict]:
        """Convert FusionResult list into the [N]-keyed source_map."""
        source_map: Dict[str, Dict] = {}
        for i, result in enumerate(fused, start=1):
            key = f"[{i}]"
            source_map[key] = result.as_source_map_entry()

        trace.append(f"📊 Source map built: {len(source_map)} citable entries")
        return source_map
