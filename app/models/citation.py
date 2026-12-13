"""
app.models.citation
===================
Citation and AnswerWithCitations dataclasses for provenance tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class Citation:
    """A verifiable citation linking an answer claim to its source document.

    Attributes:
        claim:           Short label identifying the cited reference (e.g. "Reference [2]").
        source_document: Human-readable name of the originating document.
        source_text:     Raw text snippet from the source (first 200 chars of chunk).
        confidence:      Cosine similarity score in [0, 1]; 0.5 for keyword-fallback results.
        reasoning_path:  Ordered list of reasoning steps leading to this citation
                         (e.g. ["Entity: GraphRAG"]).
    """

    claim: str
    source_document: str
    source_text: str
    confidence: float
    reasoning_path: List[str] = field(default_factory=list)


@dataclass
class AnswerWithCitations:
    """The final LLM-generated answer together with its full provenance chain.

    Attributes:
        answer:         Raw answer text produced by the LLM (may contain [N] markers).
        citations:      Resolved Citation objects, one per unique [N] reference used.
        reasoning_trace: Ordered list of human-readable steps the retrieval pipeline
                         followed to produce this answer.
    """

    answer: str
    citations: List[Citation] = field(default_factory=list)
    reasoning_trace: List[str] = field(default_factory=list)
