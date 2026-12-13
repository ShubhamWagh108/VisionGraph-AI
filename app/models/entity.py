"""
app.models.entity
=================
Entity dataclass representing a knowledge-graph node extracted from documents.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Entity:
    """A named entity extracted from a source document.

    Attributes:
        id:          Unique deterministic identifier (12-char MD5 prefix).
        name:        Entity surface form as extracted by the LLM.
        entity_type: Ontology category — PERSON | ORGANIZATION | CONCEPT |
                     TECHNOLOGY | EVENT | LOCATION.
        description: Short natural-language description derived from the source text.
        source_doc:  Human-readable name of the originating document.
        source_chunk: First 200 characters of the source text chunk.
        embedding:   Optional 384-dim cosine-normalised vector for semantic search.
    """

    id: str
    name: str
    entity_type: str
    description: str
    source_doc: str
    source_chunk: str
    embedding: Optional[List[float]] = field(default=None, repr=False)
