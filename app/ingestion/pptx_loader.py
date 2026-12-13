"""
app.ingestion.pptx_loader
==========================
Loader for parsing PowerPoint (PPTX) files.
"""

from __future__ import annotations

import io
import uuid
from typing import List, Optional
from pptx import Presentation

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)


class PPTXLoader:
    """Extracts text from PPTX files and creates DocumentChunks per slide."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None
    ) -> List[DocumentChunk]:
        """Load a PPTX and return chunks (one per slide)."""
        if not source_id:
            source_id = str(uuid.uuid4())
            
        chunks = []
        try:
            prs = Presentation(io.BytesIO(file_bytes))
            for i, slide in enumerate(prs.slides):
                slide_text = []
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        slide_text.append(shape.text)
                
                text = "\n".join(slide_text).strip()
                if text:
                    chunks.append(DocumentChunk(
                        chunk_id=str(uuid.uuid4()),
                        source_id=source_id,
                        source_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                        source_name=filename,
                        content=text,
                        metadata={"slide_count": len(prs.slides)},
                        page_number=i + 1,
                        section_name=f"Slide {i + 1}"
                    ))
                    
            log.info(f"PPTXLoader: Extracted {len(chunks)} chunks from '{filename}'.")
        except Exception as e:
            log.error(f"PPTXLoader failed for '{filename}': {e}")
            
        return chunks
