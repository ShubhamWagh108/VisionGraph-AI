"""
app.models.relationship
=======================
Relationship dataclass representing a directed edge in the knowledge graph.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Relationship:
    """A directed relationship between two entities in the knowledge graph.

    Attributes:
        source:        Name of the source entity (must match an Entity.name).
        target:        Name of the target entity (must match an Entity.name).
        relation_type: Semantic label, e.g. WORKS_FOR | CREATED | USES | LOCATED_IN.
        description:   Natural-language description of the relationship.
        source_doc:    Human-readable name of the originating document.
    """

    source: str
    target: str
    relation_type: str
    description: str
    source_doc: str
