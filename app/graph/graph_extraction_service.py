"""
app.graph.graph_extraction_service
==================================
Service for progressive entity and relationship extraction from retrieval-relevant document chunks.
Uses LLMFactory provider abstractions and guarantees no Ollama dependencies.
"""

from __future__ import annotations

import datetime
import json
from typing import Any, Dict, List, Optional

from app.embeddings.embedder import Embedder
from app.graph.graph_models import (
    ExtractedEntity,
    ExtractedRelationship,
    ExtractedSubgraph,
)
from app.models.retrieval_result import RetrievalResult
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()

_LAZY_EXTRACTION_PROMPT = """\
Analyze the following text chunk and extract:
1. KEY ENTITIES (people, organizations, concepts, technologies, events, locations)
2. RELATIONSHIPS between these entities

For each entity, provide:
- name: Exact entity name
- type: Category (e.g., PERSON, ORGANIZATION, CONCEPT, TECHNOLOGY, EVENT, LOCATION)
- description: Concise explanation based strictly on the text
- confidence: Confidence score between 0.0 and 1.0 representing extraction certainty

For each relationship, provide:
- source: Source entity name
- target: Target entity name
- type: Relationship type (e.g., WORKS_FOR, CREATED, USES, LOCATED_IN, RELATES_TO)
- description: Brief description of how they relate
- confidence: Confidence score between 0.0 and 1.0 representing extraction certainty

TEXT CHUNK:
{text}

Respond strictly in valid JSON format:
{{
  "entities": [
    {{"name": "...", "type": "...", "description": "...", "confidence": 0.95}}
  ],
  "relationships": [
    {{"source": "...", "target": "...", "type": "...", "description": "...", "confidence": 0.90}}
  ]
}}
"""

_BATCH_EXTRACTION_PROMPT = """\
Analyze the following batch of text chunks and extract:
1. KEY ENTITIES (people, organizations, concepts, technologies, events, locations)
2. RELATIONSHIPS between these entities across or within chunks

For each entity, provide:
- name: Exact entity name
- type: Category (e.g., PERSON, ORGANIZATION, CONCEPT, TECHNOLOGY, EVENT, LOCATION)
- description: Concise explanation based strictly on the text
- chunk_id: The ID of the chunk where this entity appears
- confidence: Confidence score between 0.0 and 1.0 representing extraction certainty

For each relationship, provide:
- source: Source entity name
- target: Target entity name
- type: Relationship type (e.g., WORKS_FOR, CREATED, USES, LOCATED_IN, RELATES_TO)
- description: Brief description of how they relate
- chunk_id: The primary chunk ID supporting this relationship
- confidence: Confidence score between 0.0 and 1.0 representing extraction certainty

CHUNKS:
{chunks_text}

Respond strictly in valid JSON format:
{{
  "entities": [
    {{"name": "...", "type": "...", "description": "...", "chunk_id": "...", "confidence": 0.95}}
  ],
  "relationships": [
    {{"source": "...", "target": "...", "type": "...", "description": "...", "chunk_id": "...", "confidence": 0.90}}
  ]
}}
"""


class GraphExtractionService:
    """Extracts entity and relationship subgraphs from document chunks on demand.

    Args:
        llm_provider: Optional explicit :class:`BaseLLMProvider`.
        embedder:     Optional shared :class:`Embedder`.
    """

    def __init__(
        self,
        llm_provider: Optional[BaseLLMProvider] = None,
        embedder: Optional[Embedder] = None,
    ) -> None:
        self._provider = llm_provider or LLMFactory.get()
        self._embedder = embedder or Embedder()

    def _now_iso(self) -> str:
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def extract_from_chunk(
        self,
        chunk_id: str,
        content: str,
        source_doc: str,
        page_number: int = 1,
    ) -> ExtractedSubgraph:
        """Execute LLM extraction on a single chunk and return an ExtractedSubgraph."""
        if not content or not content.strip():
            return ExtractedSubgraph(
                chunk_id=chunk_id,
                source_doc=source_doc,
                content=content,
                status="FAILED",
                graph_version=_cfg.graph_schema_version,
                page_number=page_number,
            )

        prompt = _LAZY_EXTRACTION_PROMPT.format(text=content)

        try:
            raw_response = self._provider.generate(
                query="Extract entities and relationships from this chunk in strict valid JSON format.",
                context=prompt,
                system_prompt="You are an expert entity extraction algorithm. You MUST respond strictly with valid JSON without markdown code fences or commentary.",
            )
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as exc:
            log.warning("Lazy extraction failed for chunk '%s': %s", chunk_id, exc)
            return ExtractedSubgraph(
                chunk_id=chunk_id,
                source_doc=source_doc,
                content=content,
                status="FAILED",
                graph_version=_cfg.graph_schema_version,
                page_number=page_number,
            )

        now = self._now_iso()
        raw_entities = data.get("entities", [])
        raw_relationships = data.get("relationships", [])

        entity_texts = [
            self._embedder.entity_text(
                e.get("name", ""), e.get("description", "")
            )
            for e in raw_entities if e.get("name")
        ]
        embeddings: List[List[float]] = []
        if entity_texts:
            try:
                embeddings = self._embedder.embed_batch(entity_texts)
            except Exception as emb_exc:
                log.warning("Entity embedding failed for chunk '%s': %s", chunk_id, emb_exc)
                embeddings = [[0.0] * _cfg.embedding_dim for _ in entity_texts]

        entities: List[ExtractedEntity] = []
        for raw, emb in zip([e for e in raw_entities if e.get("name")], embeddings):
            conf = float(raw.get("confidence", 1.0))
            entities.append(
                ExtractedEntity(
                    name=str(raw["name"]).strip(),
                    entity_type=str(raw.get("type", "CONCEPT")).strip().upper(),
                    description=str(raw.get("description", "")).strip(),
                    chunk_id=chunk_id,
                    embedding=emb,
                    confidence=conf,
                    source_doc=source_doc,
                    page_number=page_number,
                    graph_version=_cfg.graph_schema_version,
                    created_at=now,
                    updated_at=now,
                )
            )

        relationships: List[ExtractedRelationship] = []
        for r in raw_relationships:
            source = str(r.get("source", "")).strip()
            target = str(r.get("target", "")).strip()
            conf = float(r.get("confidence", 1.0))
            if source and target:
                relationships.append(
                    ExtractedRelationship(
                        source=source,
                        target=target,
                        relation_type=str(r.get("type", "RELATES_TO")).strip().upper().replace(" ", "_"),
                        description=str(r.get("description", "")).strip(),
                        chunk_id=chunk_id,
                        confidence=conf,
                        graph_version=_cfg.graph_schema_version,
                        created_at=now,
                        updated_at=now,
                    )
                )

        log.info(
            "Lazy extraction complete for chunk '%s': %d entities, %d relationships.",
            chunk_id, len(entities), len(relationships),
        )
        return ExtractedSubgraph(
            chunk_id=chunk_id,
            source_doc=source_doc,
            content=content,
            entities=entities,
            relationships=relationships,
            status="PROCESSED",
            graph_version=_cfg.graph_schema_version,
            page_number=page_number,
        )

    def extract_batch(
        self,
        chunks: List[RetrievalResult],
    ) -> List[ExtractedSubgraph]:
        """Execute single-pass batch LLM extraction across multiple chunks."""
        if not chunks:
            return []

        # If only 1 chunk, delegate directly to extract_from_chunk
        if len(chunks) == 1:
            c = chunks[0]
            cid = c.entity
            content = c.source_chunk or c.description or ""
            doc = c.source_doc or "unknown_doc"
            page = int(getattr(c, "page_number", 1) or 1)
            return [self.extract_from_chunk(cid, content, doc, page)]

        now = self._now_iso()
        chunk_map: Dict[str, RetrievalResult] = {}
        chunks_text_lines = []
        for c in chunks:
            cid = c.entity
            chunk_map[cid] = c
            content = c.source_chunk or c.description or ""
            chunks_text_lines.append(f"--- CHUNK ID: {cid} ---\n{content}\n")

        prompt = _BATCH_EXTRACTION_PROMPT.format(chunks_text="\n".join(chunks_text_lines))

        subgraphs: Dict[str, ExtractedSubgraph] = {}
        for cid, c in chunk_map.items():
            content = c.source_chunk or c.description or ""
            doc = c.source_doc or "unknown_doc"
            page = int(getattr(c, "page_number", 1) or 1)
            subgraphs[cid] = ExtractedSubgraph(
                chunk_id=cid,
                source_doc=doc,
                content=content,
                status="PROCESSED",
                graph_version=_cfg.graph_schema_version,
                page_number=page,
            )

        try:
            raw_response = self._provider.generate(
                query="Extract entities and relationships from this batch of chunks in strict valid JSON format.",
                context=prompt,
                system_prompt="You are an expert entity extraction algorithm. You MUST respond strictly with valid JSON without markdown code fences or commentary.",
            )
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as exc:
            log.warning("Batch extraction failed for %d chunks: %s", len(chunks), exc)
            for sub in subgraphs.values():
                sub.status = "FAILED"
            return list(subgraphs.values())

        raw_entities = data.get("entities", [])
        raw_relationships = data.get("relationships", [])

        entity_texts = [
            self._embedder.entity_text(
                e.get("name", ""), e.get("description", "")
            )
            for e in raw_entities if e.get("name")
        ]
        embeddings: List[List[float]] = []
        if entity_texts:
            try:
                embeddings = self._embedder.embed_batch(entity_texts)
            except Exception as emb_exc:
                log.warning("Batch entity embedding failed: %s", emb_exc)
                embeddings = [[0.0] * _cfg.embedding_dim for _ in entity_texts]

        fallback_cid = list(chunk_map.keys())[0]

        for raw, emb in zip([e for e in raw_entities if e.get("name")], embeddings):
            cid = str(raw.get("chunk_id", fallback_cid)).strip()
            if cid not in subgraphs:
                cid = fallback_cid
            cobj = chunk_map[cid]
            doc = cobj.source_doc or "unknown_doc"
            page = int(getattr(cobj, "page_number", 1) or 1)
            conf = float(raw.get("confidence", 1.0))

            subgraphs[cid].entities.append(
                ExtractedEntity(
                    name=str(raw["name"]).strip(),
                    entity_type=str(raw.get("type", "CONCEPT")).strip().upper(),
                    description=str(raw.get("description", "")).strip(),
                    chunk_id=cid,
                    embedding=emb,
                    confidence=conf,
                    source_doc=doc,
                    page_number=page,
                    graph_version=_cfg.graph_schema_version,
                    created_at=now,
                    updated_at=now,
                )
            )

        for r in raw_relationships:
            source = str(r.get("source", "")).strip()
            target = str(r.get("target", "")).strip()
            conf = float(r.get("confidence", 1.0))
            cid = str(r.get("chunk_id", fallback_cid)).strip()
            if cid not in subgraphs:
                cid = fallback_cid

            if source and target:
                subgraphs[cid].relationships.append(
                    ExtractedRelationship(
                        source=source,
                        target=target,
                        relation_type=str(r.get("type", "RELATES_TO")).strip().upper().replace(" ", "_"),
                        description=str(r.get("description", "")).strip(),
                        chunk_id=cid,
                        confidence=conf,
                        graph_version=_cfg.graph_schema_version,
                        created_at=now,
                        updated_at=now,
                    )
                )

        log.info(
            "Batch extraction complete across %d chunks: %d entities, %d relationships.",
            len(subgraphs),
            sum(len(s.entities) for s in subgraphs.values()),
            sum(len(s.relationships) for s in subgraphs.values()),
        )
        return list(subgraphs.values())
