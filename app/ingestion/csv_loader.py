"""
app.ingestion.csv_loader
=========================
Loader for parsing CSV files.
"""

from __future__ import annotations

import io
import uuid
from typing import List, Optional
import pandas as pd

from app.models.document_chunk import DocumentChunk
from app.utils.logger import get_logger

log = get_logger(__name__)


class CSVLoader:
    """Extracts text from CSV files by batching rows."""

    @staticmethod
    def load(
        file_bytes: bytes,
        filename: str,
        source_id: Optional[str] = None,
        rows_per_chunk: int = 50
    ) -> List[DocumentChunk]:
        """Load a CSV and return chunks (batched by rows)."""
        if not source_id:
            source_id = str(uuid.uuid4())
            
        chunks = []
        try:
            df = pd.read_csv(io.BytesIO(file_bytes))
            
            for i in range(0, len(df), rows_per_chunk):
                batch = df.iloc[i : i + rows_per_chunk]
                text = batch.to_csv(index=False)
                
                chunks.append(DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    source_id=source_id,
                    source_type="text/csv",
                    source_name=filename,
                    content=text,
                    metadata={"total_rows": len(df)},
                    section_name=f"Rows {i} to {i + len(batch)}"
                ))
                    
            log.info(f"CSVLoader: Extracted {len(chunks)} chunks from '{filename}'.")
        except Exception as e:
            log.error(f"CSVLoader failed for '{filename}': {e}")
            
        return chunks
