"""
app.ingestion.layout_parser
===========================
Layout-aware parsing engine extracting distinct structural modalities
(Paragraphs, Headings, Tables, Images, Charts, Diagrams, Captions) from documents.

Utilizes Docling Hi-Res document layout structure when available, with intelligent
markdown structure decomposition and heuristics as fallback.
"""

from __future__ import annotations

import re
import uuid
from typing import List, Optional, Any

from app.models.retrieval_object import RetrievalObject
from app.utils.logger import get_logger

log = get_logger(__name__)


class LayoutParser:
    """Parses raw text or markdown into structured multimodal RetrievalObjects."""

    @classmethod
    def parse_markdown(
        cls,
        markdown_text: str,
        source_id: str,
        source_name: str,
        source_type: str = "application/pdf",
        parser_version: str = "docling-layout-2.0",
    ) -> List[RetrievalObject]:
        """Decompose markdown layout into specialized modality objects."""
        if not markdown_text or not markdown_text.strip():
            return []

        objects: List[RetrievalObject] = []
        blocks = [b.strip() for b in markdown_text.split("\n\n") if b.strip()]
        current_section = "Document Root"
        page_num = 1

        for idx, block in enumerate(blocks):
            obj_id = str(uuid.uuid4())
            modality = "paragraph"

            # Check page markers e.g. <!-- page 2 -->
            if "<!-- page" in block.lower():
                m = re.search(r"page\s+(\d+)", block, re.IGNORECASE)
                if m:
                    page_num = int(m.group(1))
                continue

            # Detect Headings
            if block.startswith("#"):
                modality = "heading"
                lines = block.split("\n")
                heading_text = lines[0].lstrip("#").strip()
                if heading_text:
                    current_section = heading_text
                content = block
            # Detect Tables
            elif "|" in block and ("---" in block or "-|-" in block):
                modality = "table"
                # Enrich table content with context
                content = f"[Table in Section: {current_section}]\n{block}"
            # Detect Images / Figures / Charts / Diagrams
            elif block.startswith("![") or "![image]" in block.lower() or "![chart]" in block.lower():
                img_match = re.search(r"!\[(.*?)\]\((.*?)\)", block)
                alt_text = img_match.group(1) if img_match else "Figure"
                uri = img_match.group(2) if img_match else None
                if any(w in alt_text.lower() for w in ["chart", "plot", "graph"]):
                    modality = "chart"
                elif any(w in alt_text.lower() for w in ["diagram", "workflow", "architecture"]):
                    modality = "diagram"
                else:
                    modality = "image"
                content = f"[Visual Figure: {alt_text} in Section: {current_section}]"
                obj = RetrievalObject(
                    chunk_id=obj_id,
                    source_id=source_id,
                    source_type=source_type,
                    source_name=source_name,
                    content=content,
                    modality=modality,
                    section_name=current_section,
                    page_number=page_num,
                    visual_uri=uri,
                    parser_version=parser_version,
                    metadata={"alt_text": alt_text, "element_index": idx},
                )
                objects.append(obj)
                continue
            # Detect Captions
            elif block.lower().startswith("figure ") or block.lower().startswith("table "):
                modality = "caption"
                content = block
            else:
                modality = "paragraph"
                content = block

            obj = RetrievalObject(
                chunk_id=obj_id,
                source_id=source_id,
                source_type=source_type,
                source_name=source_name,
                content=content[:4000],  # safety length bound
                modality=modality,
                section_name=current_section,
                page_number=page_num,
                parser_version=parser_version,
                metadata={"element_index": idx},
            )
            objects.append(obj)

        log.info("LayoutParser extracted %d layout objects from '%s' (modalities: %s)",
                 len(objects), source_name, set(o.modality for o in objects))
        return objects
