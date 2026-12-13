"""
app.ingestion.document_processor
==================================
High-level orchestrator that converts a raw document into graph nodes
and edges — the single entry point for the ingestion pipeline.

Pipeline:
  1. (Optional) Chunk large documents via ``chunking.py``.
  2. Extract entities and relationships via ``EntityExtractor``.
  3. Persist entities and relationships via ``GraphBuilder``.

Usage::

    processor = DocumentProcessor(extractor, builder)
    entities, relationships = processor.process(text, doc_name)
"""

from __future__ import annotations

from typing import List, Tuple

from app.graph.graph_builder import GraphBuilder
from app.ingestion.chunking import chunk_text
from app.ingestion.entity_extractor import EntityExtractor
from app.models.entity import Entity
from app.models.relationship import Relationship
from app.utils.logger import get_logger

log = get_logger(__name__)

# Documents shorter than this are processed in one shot (no chunking)
_CHUNK_THRESHOLD_CHARS = 1_000


class DocumentProcessor:
    """Orchestrates the full ingestion pipeline for a single document.

    Args:
        extractor: Configured :class:`EntityExtractor` for LLM extraction.
        builder:   Open :class:`GraphBuilder` for persisting to Neo4j.
    """

    def __init__(self, extractor: EntityExtractor, builder: GraphBuilder) -> None:
        self._extractor = extractor
        self._builder = builder

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process(
        self,
        text: str,
        doc_name: str,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ) -> Tuple[List[Entity], List[Relationship]]:
        """Ingest *text* into the knowledge graph.

        For short documents (< ``_CHUNK_THRESHOLD_CHARS`` chars), the full
        text is processed in one LLM call.  Longer documents are split into
        overlapping chunks, each processed independently, and results merged.

        Args:
            text:          Raw document text.
            doc_name:      Human-readable document identifier.
            chunk_size:    Characters per chunk for long documents.
            chunk_overlap: Overlap between consecutive chunks.

        Returns:
            Aggregated (entities, relationships) across all chunks.
        """
        log.info("Processing document: '%s' (%d chars)", doc_name, len(text))

        all_entities: List[Entity] = []
        all_relationships: List[Relationship] = []

        if len(text) <= _CHUNK_THRESHOLD_CHARS:
            chunks = [text.strip()]
        else:
            chunks = chunk_text(text, chunk_size=chunk_size, overlap=chunk_overlap)
            log.info("Document split into %d chunk(s)", len(chunks))

        seen_entity_ids: set[str] = set()

        for i, chunk in enumerate(chunks):
            log.debug("Processing chunk %d/%d", i + 1, len(chunks))
            entities, relationships = self._extractor.extract(chunk, doc_name)

            # De-duplicate entities by id across chunks
            for ent in entities:
                if ent.id not in seen_entity_ids:
                    seen_entity_ids.add(ent.id)
                    all_entities.append(ent)

            all_relationships.extend(relationships)

        # Persist to Neo4j
        self._builder.add_entities_batch(all_entities)
        self._builder.add_relationships_batch(all_relationships)

        log.info(
            "Ingestion complete for '%s': %d entities, %d relationships persisted",
            doc_name, len(all_entities), len(all_relationships),
        )
        return all_entities, all_relationships
