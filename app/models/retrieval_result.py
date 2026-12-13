"""
app.models.retrieval_result
============================
Typed data models for the hybrid retrieval pipeline.

Three dataclasses are defined here:

- ``RetrievalResult``  — the normalised output of any single retriever
  (VectorRetriever, BM25Retriever).  Replaces the raw ``Dict`` that the
  old code passed around.

- ``GraphResult``      — extends RetrievalResult with graph-specific fields
  (entity_path, relationship_path, graph_score).  Produced by GraphRetriever.

- ``FusionResult``     — the final output of FusionRetriever after Reciprocal
  Rank Fusion (RRF).  Carries the merged rank, per-retriever original scores,
  contributing retriever names, and a normalised confidence score.

All three are plain dataclasses so they remain framework-agnostic and are
trivially JSON-serialisable (via ``dataclasses.asdict``), making them
compatible with future LangGraph Tool / Agent wiring without modification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Base retrieval result
# ---------------------------------------------------------------------------

@dataclass
class RetrievalResult:
    """A single retrieval hit from any individual retriever.

    Attributes:
        entity:           Entity name (surface form from Neo4j).
        description:      Entity description text.
        source_doc:       Human-readable name of the originating document.
        source_chunk:     First 200 characters of the source text chunk.
        entity_type:      Ontology category (PERSON, CONCEPT, …).
        score:            Retriever-specific relevance score in [0, 1].
                          For VectorRetriever this is cosine similarity;
                          for BM25Retriever it is normalised BM25 score.
        retriever_name:   Identifier of the retriever that produced this hit.
                          One of ``"vector"``, ``"bm25"``, ``"graph"``.
        latency_ms:       Wall-clock retrieval latency in milliseconds.
                          Populated by the retriever before returning.
    """

    entity: str
    description: str
    source_doc: str
    source_chunk: str
    entity_type: str
    score: float
    retriever_name: str
    latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Graph-specific result
# ---------------------------------------------------------------------------

@dataclass
class GraphResult:
    """A retrieval hit produced by GraphRetriever (multi-hop graph traversal).

    Inherits the same provenance fields as ``RetrievalResult`` but adds
    path information for graph-reasoning context generation.

    Attributes:
        entity:            Entity name of the *related* entity found.
        description:       Entity description.
        source_doc:        Originating document.
        source_chunk:      Source text chunk (200-char prefix).
        entity_type:       Ontology category.
        graph_score:       Score derived from hop distance.
                           ``1.0 / hop_distance`` so closer entities score
                           higher (hop 1 → 1.0, hop 2 → 0.5, …).
        retriever_name:    Always ``"graph"`` for this type.
        entity_path:       Ordered list of entity names from seed to this node.
                           Example: [``"GraphRAG"``, ``"Microsoft Research"``].
        relationship_path: Ordered list of relationship descriptions along the
                           traversal path (one fewer element than entity_path).
        hop_distance:      Number of graph hops from the seed entity.
        seed_entity:       Name of the seed entity that was expanded.
        latency_ms:        Wall-clock latency in milliseconds.
    """

    entity: str
    description: str
    source_doc: str
    source_chunk: str
    entity_type: str
    graph_score: float
    retriever_name: str = "graph"
    entity_path: List[str] = field(default_factory=list)
    relationship_path: List[str] = field(default_factory=list)
    hop_distance: int = 1
    seed_entity: str = ""
    latency_ms: float = 0.0

    @property
    def score(self) -> float:
        """Alias so FusionRetriever can treat GraphResult uniformly."""
        return self.graph_score


# ---------------------------------------------------------------------------
# Fusion result
# ---------------------------------------------------------------------------

@dataclass
class FusionResult:
    """A retrieval hit after Reciprocal Rank Fusion across all retrievers.

    Produced exclusively by ``FusionRetriever``.  Every field needed for
    citation generation and UI display is preserved here so callers never
    need to look back at the individual retriever outputs.

    Attributes:
        entity:            Entity name (deduplicated, case-normalised).
        description:       Entity description.
        source_doc:        Originating document.
        source_chunk:      Source text chunk.
        entity_type:       Ontology category.
        final_rank:        1-based rank after RRF (1 = best).
        confidence_score:  Normalised RRF score in [0, 1].
        retrieval_sources: Names of retrievers that returned this entity
                           (e.g. ``["vector", "bm25"]``).
        original_scores:   Dict mapping retriever name → raw score before
                           fusion (e.g. ``{"vector": 0.91, "bm25": 0.74}``).
        rrf_score:         Raw un-normalised RRF score (sum of 1/(k+rank) terms).
        entity_path:       Graph path (populated only if graph retriever contributed).
        relationship_path: Relationship descriptions along the graph path.
        graph_score:       Raw graph score (0.0 if graph retriever did not contribute).
    """

    entity: str
    description: str
    source_doc: str
    source_chunk: str
    entity_type: str
    final_rank: int
    confidence_score: float
    retrieval_sources: List[str] = field(default_factory=list)
    original_scores: Dict[str, float] = field(default_factory=dict)
    rrf_score: float = 0.0
    entity_path: List[str] = field(default_factory=list)
    relationship_path: List[str] = field(default_factory=list)
    graph_score: float = 0.0

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def as_source_map_entry(self) -> Dict:
        """Convert to the dict format expected by ``CitationVerifier``.

        Returns a dict with keys: document, text, entity, similarity_score,
        retrieval_source, entity_path, relationship_path.
        """
        return {
            "document": self.source_doc,
            "text": self.source_chunk,
            "entity": self.entity,
            "similarity_score": self.confidence_score,
            "retrieval_source": ", ".join(self.retrieval_sources),
            "entity_path": self.entity_path,
            "relationship_path": self.relationship_path,
        }
