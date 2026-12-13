"""
app.vision.vision_extractor
===========================
Orchestrates vision extraction by coordinating the reasoner, parser, and embedder.
"""

from __future__ import annotations

import json
from typing import List, Tuple
from ollama import Client as OllamaClient

from app.embeddings.embedder import Embedder
from app.models.entity import Entity
from app.models.relationship import Relationship
from app.vision.image_reasoner import ImageReasoner
from app.utils.helpers import make_entity_id
from app.utils.logger import get_logger

log = get_logger(__name__)

class VisionExtractor:
    """Extracts entities and relationships from images using a vision LLM."""

    def __init__(
        self,
        ollama_client: OllamaClient,
        vision_model: str,
        embedder: Embedder,
    ) -> None:
        self.client = ollama_client
        self.vision_model = vision_model
        self.embedder = embedder
        self.reasoner = ImageReasoner(ollama_client, vision_model)

    def extract(
        self,
        b64_image: str,
        source_doc: str,
    ) -> Tuple[List[Entity], List[Relationship]]:
        """
        Extract entities and relationships from a base64 image.
        
        Steps:
        1. Classify image type.
        2. Get specific extraction prompt.
        3. Call Vision LLM (JSON format).
        4. Embed and hydrate.
        """
        category = self.reasoner.classify_image(b64_image)
        log.info(f"VisionExtractor: Image '{source_doc}' classified as {category}")
        
        prompt = self.reasoner.get_prompt_for_category(category)

        try:
            response = self.client.chat(
                model=self.vision_model,
                messages=[{
                    "role": "user",
                    "content": prompt,
                    "images": [b64_image]
                }],
                format="json",
            )
            data = json.loads(response["message"]["content"])
        except Exception as exc:
            log.warning(f"Vision LLM extraction failed for '{source_doc}': {exc}")
            return [], []

        raw_entities = data.get("entities", [])
        raw_relationships = data.get("relationships", [])

        # Embed entities
        entity_texts = [
            self.embedder.entity_text(e.get("name", ""), e.get("description", ""))
            for e in raw_entities
        ]
        embeddings = self.embedder.embed_batch(entity_texts)

        # Hydrate Entities
        entities: List[Entity] = []
        for raw, emb in zip(raw_entities, embeddings):
            entities.append(
                Entity(
                    id=make_entity_id(raw["name"], source_doc),
                    name=raw["name"],
                    entity_type=raw.get("type", "CONCEPT"),
                    description=raw.get("description", ""),
                    source_doc=source_doc,
                    source_chunk=f"[{category} IMAGE CONTENT]",
                    embedding=emb,
                )
            )

        # Hydrate Relationships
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
            "Vision Extracted %d entities, %d relationships from '%s'",
            len(entities), len(relationships), source_doc,
        )
        return entities, relationships
