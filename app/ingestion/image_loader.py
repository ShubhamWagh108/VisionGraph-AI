"""
app.ingestion.image_loader
===========================
Loader for parsing Images (PNG, JPG) and preparing them for Vision Knowledge Extraction.
"""

from __future__ import annotations

import io
import uuid
import base64
from typing import List, Optional
from PIL import Image

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)


class ImageLoader:
    """Prepares an image for Vision-Based Extraction by encoding it to base64."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None
    ) -> List[DocumentChunk]:
        """Load an image and return a single chunk with the base64 encoded image."""
        if not source_id:
            source_id = str(uuid.uuid4())
            
        chunks = []
        try:
            image = Image.open(io.BytesIO(file_bytes))
            
            # Encode image bytes to base64 string
            b64_encoded = base64.b64encode(file_bytes).decode('utf-8')
            
            chunks.append(DocumentChunk(
                chunk_id=str(uuid.uuid4()),
                source_id=source_id,
                source_type="image",
                source_name=filename,
                content=b64_encoded,
                metadata={"image_format": image.format, "size": image.size, "is_base64_image": True},
                section_name="Image"
            ))
                    
            log.info(f"ImageLoader: Encoded image '{filename}' for vision extraction.")
        except Exception as e:
            log.error(f"ImageLoader failed for '{filename}': {e}")
            
        return chunks
