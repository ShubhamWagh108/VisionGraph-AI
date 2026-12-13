"""
app.utils.helpers
=================
Shared utility functions used across multiple modules.
"""

from __future__ import annotations

import hashlib


def make_entity_id(name: str, source_doc: str) -> str:
    """Generate a deterministic, collision-resistant 12-char entity ID.

    Uses the first 12 hex characters of MD5(f"{name}_{source_doc}").
    The same (name, source_doc) pair always produces the same ID, making
    MERGE operations in Neo4j idempotent.

    Args:
        name:       Entity surface form.
        source_doc: Human-readable document name.

    Returns:
        12-character lowercase hex string.
    """
    return hashlib.md5(f"{name}_{source_doc}".encode()).hexdigest()[:12]


def truncate(text: str, max_chars: int = 200, suffix: str = "...") -> str:
    """Truncate *text* to at most *max_chars* characters, appending *suffix*.

    Args:
        text:      Input string.
        max_chars: Maximum length of returned string before suffix.
        suffix:    Appended when truncation occurs (default: "...").

    Returns:
        Original string if short enough, else the truncated version.
    """
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + suffix


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Clamp *value* to the range [*lo*, *hi*].

    Primarily used to ensure cosine similarity scores stay in [0, 1]
    before storing them as citation confidence values.
    """
    return max(lo, min(hi, value))
