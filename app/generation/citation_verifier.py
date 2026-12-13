"""
app.generation.citation_verifier
==================================
Citation extraction and provenance resolution.

Takes the raw LLM answer string and the source map produced by
``RetrievalService``, extracts [N] references via regex, and resolves each
to a typed ``Citation`` dataclass carrying the real similarity score as
confidence.
"""

from __future__ import annotations

import re
from typing import Dict, List

from app.models.citation import Citation
from app.utils.helpers import clamp
from app.utils.logger import get_logger

log = get_logger(__name__)

_REF_PATTERN = re.compile(r"\[(\d+)\]")


class CitationVerifier:
    """Extracts and verifies citations from an LLM answer.

    Stateless — create once and call ``verify`` for each answer.
    """

    def verify(
        self,
        answer: str,
        source_map: Dict[str, Dict],
    ) -> List[Citation]:
        """Parse [N] references from *answer* and resolve each to a Citation.

        Steps:
        1. Find all [N] patterns in the answer text.
        2. De-duplicate reference numbers.
        3. Look each up in *source_map* (keys like "[1]", "[2]", …).
        4. Build a :class:`Citation` per resolved reference, using the
           ``similarity_score`` stored in the source map as confidence.

        Args:
            answer:     Raw LLM answer (may contain [1], [2], … inline refs).
            source_map: Dict mapping "[N]" to provenance dicts with keys:
                        document, text, entity, similarity_score.

        Returns:
            List of resolved :class:`Citation` objects, sorted by ref number.
            References that appear in the answer but not in source_map are
            silently skipped.
        """
        ref_numbers = sorted(set(_REF_PATTERN.findall(answer)), key=int)
        citations: List[Citation] = []

        for ref in ref_numbers:
            key = f"[{ref}]"
            if key not in source_map:
                log.debug("Reference %s not in source_map — skipping", key)
                continue

            src = source_map[key]
            confidence = clamp(float(src.get("similarity_score", 0.85)))
            citations.append(
                Citation(
                    claim=f"Reference {key}",
                    source_document=src.get("document", ""),
                    source_text=src.get("text", ""),
                    confidence=confidence,
                    reasoning_path=[f"Entity: {src.get('entity', '')}"],
                )
            )

        log.info(
            "CitationVerifier: %d/%d references resolved",
            len(citations), len(ref_numbers),
        )
        return citations
