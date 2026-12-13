"""
app.ingestion.unified_ingestion
===============================
Unified ingestion router that delegates to format-specific loaders, generates
embeddings, and orchestrates Neo4j persistence via the existing GraphBuilder.
"""

from __future__ import annotations

import os
from typing import List, Tuple
import uuid

from app.ingestion.pdf_loader import PDFLoader
from app.ingestion.docx_loader import DOCXLoader
from app.ingestion.pptx_loader import PPTXLoader
from app.ingestion.csv_loader import CSVLoader
from app.ingestion.excel_loader import ExcelLoader
from app.ingestion.image_loader import ImageLoader

from app.models.document_chunk import DocumentChunk
from app.embeddings.embedder import Embedder
from app.graph.graph_builder import GraphBuilder
from app.ingestion.entity_extractor import EntityExtractor
from app.models.entity import Entity
from app.models.relationship import Relationship
from app.vision.vision_extractor import VisionExtractor
from app.utils.logger import get_logger

log = get_logger(__name__)


class UnifiedIngestor:
    """Routes files to appropriate loaders, generates embeddings, and persists to Neo4j."""

    def __init__(
        self,
        extractor: EntityExtractor,
        builder: GraphBuilder,
        embedder: Embedder,
        vision_extractor: VisionExtractor | None = None
    ) -> None:
        self._extractor = extractor
        self._builder = builder
        self._embedder = embedder
        self._vision_extractor = vision_extractor

    def load_and_embed_chunks(self, file_bytes: bytes, filename: str) -> List[DocumentChunk]:
        """Extract chunks from a file and compute vector embeddings without extracting KG entities."""
        log.info(f"UnifiedIngestion: Extracting and embedding chunks for '{filename}'")
        ext = os.path.splitext(filename)[1].lower()
        chunks: List[DocumentChunk] = []
        source_id = str(uuid.uuid4())

        if ext == ".pdf":
            chunks = PDFLoader.load(file_bytes, filename, source_id)
        elif ext == ".docx":
            chunks = DOCXLoader.load(file_bytes, filename, source_id)
        elif ext in [".pptx", ".ppt"]:
            chunks = PPTXLoader.load(file_bytes, filename, source_id)
        elif ext == ".csv":
            chunks = CSVLoader.load(file_bytes, filename, source_id)
        elif ext in [".xlsx", ".xls"]:
            chunks = ExcelLoader.load(file_bytes, filename, source_id)
        elif ext in [".png", ".jpg", ".jpeg"]:
            chunks = ImageLoader.load(file_bytes, filename, source_id)
        else:
            log.warning(f"Unsupported file extension: {ext}. Falling back to plain text decoding.")
            try:
                text = file_bytes.decode('utf-8')
                chunks.append(DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    source_id=source_id,
                    source_type="text/plain",
                    source_name=filename,
                    content=text,
                    modality="text",
                    graph_status="UNPROCESSED"
                ))
            except Exception as e:
                log.error(f"Failed to decode text from '{filename}': {e}")
                return []

        if not chunks:
            return []

        # Generate multimodal embeddings via ModalityRouter
        try:
            from app.ingestion.routers.modality_router import ModalityRouter
            ModalityRouter.process_objects(chunks)
        except Exception as e:
            log.error(f"Multimodal embedding generation failed for '{filename}': {e}")
            # Fallback to standard embedder
            texts = [c.content for c in chunks]
            embeddings = self._embedder.embed_batch(texts)
            for c, emb in zip(chunks, embeddings):
                c.embedding = emb

        return chunks

    def ingest_file(self, file_bytes: bytes, filename: str) -> Tuple[List[Entity], List[Relationship]]:
        """Main entry point for processing an uploaded file."""
        log.info(f"UnifiedIngestion: Starting process for '{filename}'")
        ext = os.path.splitext(filename)[1].lower()
        
        chunks: List[DocumentChunk] = []
        source_id = str(uuid.uuid4())
        
        # 1. Route to format-specific loader
        if ext == ".pdf":
            chunks = PDFLoader.load(file_bytes, filename, source_id)
        elif ext in [".docx", ".doc"]:
            chunks = DOCXLoader.load(file_bytes, filename, source_id)
        elif ext in [".pptx", ".ppt"]:
            chunks = PPTXLoader.load(file_bytes, filename, source_id)
        elif ext == ".csv":
            chunks = CSVLoader.load(file_bytes, filename, source_id)
        elif ext in [".xlsx", ".xls"]:
            chunks = ExcelLoader.load(file_bytes, filename, source_id)
        elif ext in [".png", ".jpg", ".jpeg"]:
            chunks = ImageLoader.load(file_bytes, filename, source_id)
        else:
            log.warning(f"Unsupported file extension: {ext}. Falling back to plain text decoding.")
            try:
                text = file_bytes.decode('utf-8')
                chunks.append(DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    source_id=source_id,
                    source_type="text/plain",
                    source_name=filename,
                    content=text
                ))
            except Exception as e:
                log.error(f"Failed to decode text from '{filename}': {e}")
                return [], []
                
        if not chunks:
            log.warning(f"No content extracted from '{filename}'")
            return [], []
            
        # 2. Embed chunks and pass to existing Graph EntityExtractor
        all_entities: List[Entity] = []
        all_relationships: List[Relationship] = []
        seen_entity_ids: set[str] = set()
        
        for i, chunk in enumerate(chunks):
            log.debug(f"Processing chunk {i+1}/{len(chunks)} from '{filename}'")
            
            # Formulate the provenance citation string
            # e.g., [Source: Report.pdf Page 4]
            citation_parts = [f"Source: {chunk.source_name}"]
            if chunk.section_name:
                citation_parts.append(chunk.section_name)
            elif chunk.page_number:
                citation_parts.append(f"Page {chunk.page_number}")
            
            provenance = f"[{' '.join(citation_parts)}]"
            
            # Pass to appropriate extractor
            if chunk.source_type == "image":
                if not self._vision_extractor:
                    log.error("VisionExtractor is not configured, cannot process image chunk.")
                    continue
                # For images, chunk.content holds the base64 encoded image
                entities, relationships = self._vision_extractor.extract(chunk.content, source_doc=provenance)
            else:
                # We override doc_name with the provenance string so it propagates into Neo4j schema
                entities, relationships = self._extractor.extract(chunk.content, source_doc=provenance)
            
            for ent in entities:
                if ent.id not in seen_entity_ids:
                    seen_entity_ids.add(ent.id)
                    all_entities.append(ent)
            
            all_relationships.extend(relationships)
            
        # 3. Persist to Neo4j using existing GraphBuilder
        self._builder.add_entities_batch(all_entities)
        self._builder.add_relationships_batch(all_relationships)
        
        log.info(
            f"Ingestion complete for '{filename}': {len(all_entities)} entities, {len(all_relationships)} relationships persisted."
        )
        return all_entities, all_relationships
