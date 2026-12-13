"""
app.ingestion.chunking
======================
Text chunking utilities for splitting large documents before extraction.

These functions are framework-agnostic and have no external dependencies
beyond the standard library.
"""

from __future__ import annotations

from typing import List


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
) -> List[str]:
    """Split *text* into overlapping character-based chunks.

    A simple sliding-window splitter suitable for short-to-medium documents.
    For production use cases, replace with a sentence-aware or token-aware
    splitter (e.g. ``langchain.text_splitter.RecursiveCharacterTextSplitter``).

    Args:
        text:       Raw input text.
        chunk_size: Maximum characters per chunk (default 500).
        overlap:    Characters of overlap between consecutive chunks (default 50).

    Returns:
        List of non-empty text strings, each at most ``chunk_size`` chars.
    """
    if not text or not text.strip():
        return []

    text = text.strip()
    chunks: List[str] = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap

    return chunks


def split_by_paragraph(text: str) -> List[str]:
    """Split *text* on blank lines, returning non-empty paragraphs.

    Useful as a pre-processing step before ``chunk_text`` when the input
    is well-structured prose.

    Args:
        text: Raw input text.

    Returns:
        List of paragraph strings with leading/trailing whitespace stripped.
    """
    paragraphs = [p.strip() for p in text.split("\n\n")]
    return [p for p in paragraphs if p]
