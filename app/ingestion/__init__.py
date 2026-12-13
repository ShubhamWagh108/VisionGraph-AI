"""app.ingestion — public re-exports."""

from app.ingestion.chunking import chunk_text, split_by_paragraph
from app.ingestion.entity_extractor import EntityExtractor
from app.ingestion.document_processor import DocumentProcessor

__all__ = [
    "chunk_text", "split_by_paragraph",
    "EntityExtractor",
    "DocumentProcessor",
]
