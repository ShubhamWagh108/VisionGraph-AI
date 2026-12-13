"""
app.ingestion.pdf_loader
=========================
Loader for parsing PDF files and chunking them in a page-aware manner.
"""

from __future__ import annotations

import io
import os
import tempfile
import uuid
from typing import List, Optional

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)

try:
    from docling.document_converter import DocumentConverter
    _DOCLING_AVAILABLE = True
except ImportError:
    _DOCLING_AVAILABLE = False


class PDFLoader:
    """Extracts text and structure from PDF files using Docling Hi-Res parser (with PyMuPDF fallback)."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None
    ) -> List[DocumentChunk]:
        """Load a PDF and return a list of rich DocumentChunks."""
        if not source_id:
            source_id = str(uuid.uuid4())

        chunks: List[DocumentChunk] = []

        # Try Docling Hi-Res Parser first
        if _DOCLING_AVAILABLE:
            temp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
                    tf.write(file_bytes)
                    temp_path = tf.name

                converter = DocumentConverter()
                conv_res = converter.convert(temp_path)
                doc = conv_res.document

                # Extract markdown or structured content
                md_content = doc.export_to_markdown()
                if md_content.strip():
                    # Split into reasonable chunks by double newline / sections if large
                    raw_sections = [s.strip() for s in md_content.split("\n\n## ") if s.strip()]
                    if not raw_sections:
                        raw_sections = [md_content.strip()]

                    for idx, sec_text in enumerate(raw_sections):
                        sec_title = f"Section {idx + 1}"
                        if sec_text.startswith("#"):
                            first_line = sec_text.split("\n")[0].lstrip("#").strip()
                            if first_line:
                                sec_title = first_line

                        modality = "table" if "|" in sec_text and "---" in sec_text else "text"

                        chunk = DocumentChunk(
                            chunk_id=str(uuid.uuid4()),
                            source_id=source_id,
                            source_type="application/pdf",
                            source_name=filename,
                            content=sec_text[:3000],  # cap length per chunk
                            metadata={"parser": "docling_hi_res", "chunk_index": idx},
                            page_number=idx + 1,
                            section_name=sec_title,
                            modality=modality,
                            graph_status="UNPROCESSED"
                        )
                        chunks.append(chunk)

                log.info(f"PDFLoader (Docling): Extracted {len(chunks)} chunks from '{filename}'.")
                if chunks:
                    return chunks
            except Exception as e:
                log.warning(f"PDFLoader Docling extraction failed for '{filename}', falling back to PyMuPDF: {e}")
            finally:
                if temp_path and os.path.exists(temp_path):
                    try:
                        os.unlink(temp_path)
                    except Exception:
                        pass

        # Fallback to PyMuPDF
        try:
            import fitz
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()

                if text.strip():
                    chunk = DocumentChunk(
                        chunk_id=str(uuid.uuid4()),
                        source_id=source_id,
                        source_type="application/pdf",
                        source_name=filename,
                        content=text.strip(),
                        metadata={"page_count": len(doc), "parser": "pymupdf"},
                        page_number=page_num + 1,
                        section_name=f"Page {page_num + 1}",
                        modality="text",
                        graph_status="UNPROCESSED"
                    )
                    chunks.append(chunk)
            doc.close()
            log.info(f"PDFLoader (PyMuPDF): Extracted {len(chunks)} chunks from '{filename}'.")
        except Exception as e:
            log.error(f"PDFLoader failed for '{filename}': {e}")

        return chunks

