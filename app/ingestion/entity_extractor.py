"""
app.ingestion.entity_extractor
================================
LLM-based entity and relationship extraction from raw text.

Responsibilities:
  - Prompt the LLM (via LLMFactory / BaseLLMProvider) to identify entities and relationships.
  - Parse the structured JSON response.
  - Compute embeddings for each entity (batch, efficient).
  - Return hydrated Entity and Relationship dataclass instances.
"""

from __future__ import annotations

import json
from typing import Any, List, Optional, Tuple

from app.embeddings.embedder import Embedder
from app.llm.base import BaseLLMProvider
from app.llm.factory import LLMFactory
from app.models.entity import Entity
from app.models.relationship import Relationship
from app.utils.config import get_config
from app.utils.helpers import make_entity_id, truncate
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()

_EXTRACTION_PROMPT_TEMPLATE = """\
Analyze the following text and extract:
1. KEY ENTITIES (people, organizations, concepts, technologies, events)
2. RELATIONSHIPS between these entities

For each entity, provide:
- name: The entity name
- type: Category (PERSON, ORGANIZATION, CONCEPT, TECHNOLOGY, EVENT, LOCATION)
- description: Brief description based on the text

For each relationship, provide:
- source: Source entity name
- target: Target entity name
- type: Relationship type (e.g., WORKS_FOR, CREATED, USES, LOCATED_IN)
- description: Description of how they relate

TEXT:
{text}

Respond in JSON format:
{{
  "entities": [
    {{"name": "...", "type": "...", "description": "..."}}
  ],
  "relationships": [
    {{"source": "...", "target": "...", "type": "...", "description": "..."}}
  ]
}}
"""


class EntityExtractor:
    """Extracts entities and relationships from document text using an LLM provider.

    Args:
        llm_client_or_provider: Optional provider or legacy client argument.
        model:                  Optional model name.
        embedder:               :class:`Embedder` for computing entity embeddings.
        llm_provider:           Optional explicit :class:`BaseLLMProvider`.
    """

    def __init__(
        self,
        llm_client_or_provider: Optional[Any] = None,
        model: Optional[str] = None,
        embedder: Optional[Embedder] = None,
        llm_provider: Optional[BaseLLMProvider] = None,
    ) -> None:
        if isinstance(llm_client_or_provider, BaseLLMProvider):
            self._provider = llm_client_or_provider
        elif llm_provider is not None:
            self._provider = llm_provider
        else:
            self._provider = LLMFactory.get()
        self._model = model or _cfg.llm_model
        self._embedder = embedder or Embedder()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        text: str,
        source_doc: str,
    ) -> Tuple[List[Entity], List[Relationship]]:
        """Extract entities and relationships from *text*.

        Steps:
        1. Build the extraction prompt and call the LLM provider (JSON mode).
        2. Parse the response into raw dicts.
        3. Batch-embed all entity texts in a single model call.
        4. Construct typed Entity and Relationship dataclasses.

        Args:
            text:       Raw document text (or chunk).
            source_doc: Human-readable document name for provenance.

        Returns:
            Tuple of (entities, relationships).  Both lists may be empty on
            LLM parsing failures (logged as warnings).
        """
        prompt = _EXTRACTION_PROMPT_TEMPLATE.format(text=text)

        try:
            raw_response = self._provider.generate(
                query="Extract entities and relationships in strict valid JSON format.",
                context=prompt,
                system_prompt="You are an expert entity and relationship extraction assistant. You MUST respond with strict valid JSON only without markdown code fences or commentary.",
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
            log.warning("LLM extraction failed for doc '%s': %s", source_doc, exc)
            return [], []

        raw_entities = data.get("entities", [])
        raw_relationships = data.get("relationships", [])

        # ── Compute entity embeddings in one batch call ──────────────────
        entity_texts = [
            self._embedder.entity_text(
                e.get("name", ""), e.get("description", "")
            )
            for e in raw_entities
        ]
        embeddings = self._embedder.embed_batch(entity_texts)

        # ── Build Entity dataclasses ─────────────────────────────────────
        source_chunk = truncate(text, max_chars=200)
        entities: List[Entity] = []
        for raw, emb in zip(raw_entities, embeddings):
            entities.append(
                Entity(
                    id=make_entity_id(raw["name"], source_doc),
                    name=raw["name"],
                    entity_type=raw.get("type", "CONCEPT"),
                    description=raw.get("description", ""),
                    source_doc=source_doc,
                    source_chunk=source_chunk,
                    embedding=emb,
                )
            )

        # ── Build Relationship dataclasses ───────────────────────────────
        relationships: List[Relationship] = [
            Relationship(
                source=r["source"],
                target=r["target"],
                relation_type=r.get("type", "RELATES_TO"),
                description=r.get("description", ""),
                source_doc=source_doc,
            )
            for r in raw_relationships
        ]

        log.info(
            "Extracted %d entities, %d relationships from '%s'",
            len(entities), len(relationships), source_doc,
        )
        return entities, relationships
