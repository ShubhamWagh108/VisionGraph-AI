"""
app.ingestion.excel_loader
===========================
Loader for parsing Excel (XLSX) files.
"""

from __future__ import annotations

import io
import uuid
from typing import List, Optional
import pandas as pd

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)


class ExcelLoader:
    """Extracts text from Excel files by worksheet."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None
    ) -> List[DocumentChunk]:
        """Load an Excel file and return chunks (one per worksheet)."""
        if not source_id:
            source_id = str(uuid.uuid4())
            
        chunks = []
        try:
            # Read all sheets into a dictionary of DataFrames
            dfs = pd.read_excel(io.BytesIO(file_bytes), sheet_name=None)
            
            for sheet_name, df in dfs.items():
                # Convert sheet to CSV string representation for the LLM
                text = df.to_csv(index=False)
                
                chunks.append(DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    source_id=source_id,
                    source_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    source_name=filename,
                    content=text,
                    metadata={"sheet_name": sheet_name, "total_rows": len(df)},
                    section_name=sheet_name
                ))
                    
            log.info(f"ExcelLoader: Extracted {len(chunks)} chunks from '{filename}'.")
        except Exception as e:
            log.error(f"ExcelLoader failed for '{filename}': {e}")
            
        return chunks
