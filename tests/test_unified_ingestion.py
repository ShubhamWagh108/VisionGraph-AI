import os
import sys
import io
import pytest
from unittest.mock import MagicMock

from app.ingestion.unified_ingestion import UnifiedIngestor
from app.models.document_chunk import DocumentChunk
import pandas as pd
import docx

class TestUnifiedIngestor:
    def test_csv_routing(self):
        # Create dummy CSV
        df = pd.DataFrame({"col1": [1, 2], "col2": ["A", "B"]})
        csv_bytes = df.to_csv(index=False).encode('utf-8')
        
        extractor = MagicMock()
        extractor.extract.return_value = ([], [])
        builder = MagicMock()
        embedder = MagicMock()
        
        ingestor = UnifiedIngestor(extractor, builder, embedder)
        entities, rels = ingestor.ingest_file(csv_bytes, "test.csv")
        
        assert extractor.extract.called
        call_args = extractor.extract.call_args[1]
        assert "Source: test.csv" in call_args["doc_name"]

    def test_docx_routing(self):
        # Create dummy DOCX
        doc = docx.Document()
        doc.add_heading('Test Heading', 0)
        doc.add_paragraph('Test paragraph.')
        
        bio = io.BytesIO()
        doc.save(bio)
        docx_bytes = bio.getvalue()
        
        extractor = MagicMock()
        extractor.extract.return_value = ([], [])
        builder = MagicMock()
        embedder = MagicMock()
        
        ingestor = UnifiedIngestor(extractor, builder, embedder)
        entities, rels = ingestor.ingest_file(docx_bytes, "test.docx")
        
        assert extractor.extract.called
        call_args = extractor.extract.call_args[1]
        assert "Source: test.docx" in call_args["doc_name"]

    def test_fallback_routing(self):
        extractor = MagicMock()
        extractor.extract.return_value = ([], [])
        builder = MagicMock()
        embedder = MagicMock()
        
        ingestor = UnifiedIngestor(extractor, builder, embedder)
        entities, rels = ingestor.ingest_file(b"Plain text content", "test.unknown")
        
        assert extractor.extract.called
        call_args = extractor.extract.call_args[1]
        assert "Source: test.unknown" in call_args["doc_name"]
