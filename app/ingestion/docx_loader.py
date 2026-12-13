"""
app.ingestion.docx_loader
==========================
Loader for parsing Microsoft Word (DOCX) files.
"""

from __future__ import annotations

import io
import uuid
from typing import List, Optional
import docx

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)


class DOCXLoader:
    """Extracts text from DOCX files and creates DocumentChunks per paragraph/heading."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None
    ) -> List[DocumentChunk]:
        """Load a DOCX and return chunks (chunked roughly by headings or length)."""
        if not source_id:
            source_id = str(uuid.uuid4())
            
        chunks = []
        try:
            doc = docx.Document(io.BytesIO(file_bytes))
            current_section = "Document Start"
            current_chunk_text = []
            
            # Simple heuristic: Split on headings or if chunk gets too large
            for para in doc.paragraphs:
                text = para.text.strip()
                if not text:
                    continue
                    
                if para.style.name.startswith('Heading'):
                    # Save previous chunk
                    if current_chunk_text:
                        chunks.append(DocumentChunk(
                            chunk_id=str(uuid.uuid4()),
                            source_id=source_id,
                            source_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            source_name=filename,
                            content="\n".join(current_chunk_text),
                            metadata={"style": "heading_chunk"},
                            section_name=current_section
                        ))
                        current_chunk_text = []
                    current_section = text
                
                current_chunk_text.append(text)
                
                # Length cutoff to prevent massive chunks
                if len("\n".join(current_chunk_text)) > 1500:
                    chunks.append(DocumentChunk(
                        chunk_id=str(uuid.uuid4()),
                        source_id=source_id,
                        source_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        source_name=filename,
                        content="\n".join(current_chunk_text),
                        metadata={"style": "length_split"},
                        section_name=current_section
                    ))
                    current_chunk_text = []
                    
            # Flush remaining
            if current_chunk_text:
                chunks.append(DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    source_id=source_id,
                    source_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    source_name=filename,
                    content="\n".join(current_chunk_text),
                    metadata={"style": "tail"},
                    section_name=current_section
                ))
                
            log.info(f"DOCXLoader: Extracted {len(chunks)} chunks from '{filename}'.")
        except Exception as e:
            log.error(f"DOCXLoader failed for '{filename}': {e}")
            
        return chunks
