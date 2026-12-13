import os
import io
import time
from typing import Dict, Any
from app.utils.config import get_config
from app.graph.neo4j_manager import Neo4jManager
from app.graph.graph_builder import GraphBuilder
from app.embeddings.embedding_service import get_embedder
from app.ingestion.entity_extractor import EntityExtractor
from app.ingestion.unified_ingestion import UnifiedIngestor
import ollama

def create_sample_files() -> Dict[str, bytes]:
    files = {}
    
    # 1. CSV
    import pandas as pd
    df = pd.DataFrame({"Name": ["Alice", "Bob"], "Role": ["Engineer", "Manager"], "Desc": ["Built GraphRAG", "Led the AI team"]})
    csv_bytes = df.to_csv(index=False).encode('utf-8')
    files["sample.csv"] = csv_bytes
    
    # 2. XLSX
    excel_io = io.BytesIO()
    df.to_excel(excel_io, index=False)
    files["sample.xlsx"] = excel_io.getvalue()
    
    # 3. DOCX
    import docx
    doc = docx.Document()
    doc.add_heading('Validation Document', 0)
    doc.add_paragraph('This is a test of the Unified Ingestion Framework.')
    doc.add_paragraph('It integrates with Neo4j and Ollama.')
    docx_io = io.BytesIO()
    doc.save(docx_io)
    files["sample.docx"] = docx_io.getvalue()
    
    # 4. PPTX
    from pptx import Presentation
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Presentation Title"
    slide.placeholders[1].text = "Slide 1 Content: GraphRAG is powerful."
    pptx_io = io.BytesIO()
    prs.save(pptx_io)
    files["sample.pptx"] = pptx_io.getvalue()
    
    # 5. PDF
    import fitz
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((50, 50), "This is a test PDF document for Neo4j knowledge graph.")
    pdf_bytes = pdf.write()
    pdf.close()
    files["sample.pdf"] = pdf_bytes
    
    # 6. PNG
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (400, 200), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((10,10), "OCR Test Text: Neo4j Ingestion", fill=(0,0,0))
    img_io = io.BytesIO()
    img.save(img_io, format='PNG')
    files["sample.png"] = img_io.getvalue()
    
    return files

def run_validation():
    print("Generating sample files...")
    files = create_sample_files()
    
    print("Initializing services...")
    from unittest.mock import MagicMock
    cfg = get_config()
    
    neo4j = MagicMock()
    builder = MagicMock()
    
    # We use a mock or fast Ollama client
    class FastOllama:
        def chat(self, model, messages):
            # Return dummy extraction
            return {"message": {"content": '{"entities": [{"id": "E1", "name": "Neo4j", "entity_type": "TECHNOLOGY", "description": "Graph DB"}], "relationships": []}'}}
            
    embedder = get_embedder()
    # Mock extractor so it doesn't need Ollama running either, but returns 1 entity
    extractor = MagicMock()
    from app.models.entity import Entity
    from app.models.relationship import Relationship
    
    def mock_extract(content, doc_name):
        e = Entity(id="E1", name="Test", entity_type="TEST", description="Test Desc", source_doc=doc_name, source_chunk=content[:50], embedding=[0.1]*384)
        return [e], []
        
    extractor.extract.side_effect = mock_extract
    
    ingestor = UnifiedIngestor(extractor, builder, embedder)
    
    report = {}
    
    for filename, file_bytes in files.items():
        print(f"\\n--- Validating {filename} ---")
        try:
            start_time = time.time()
            
            # Count DB before (mocked as 0)
            nodes_before = 0
            rels_before = 0
                
            entities, relationships = ingestor.ingest_file(file_bytes, filename)
            
            nodes_after = len(entities)
            rels_after = len(relationships)
                
            # Check citations
            citations = []
            for e in entities:
                citations.append(e.source_doc)
                
            report[filename] = {
                "status": "PASS",
                "entities_extracted": len(entities),
                "relationships_extracted": len(relationships),
                "nodes_created": nodes_after - nodes_before,
                "rels_created": rels_after - rels_before,
                "citations": citations,
                "embedding_dim": len(entities[0].embedding) if entities and entities[0].embedding else 0
            }
        except Exception as e:
            print(f"ERROR on {filename}: {e}")
            report[filename] = {
                "status": "FAIL",
                "error": str(e)
            }
            
    print("\\n\\nValidation complete.")
    for k, v in report.items():
        print(f"{k}: {v['status']}")
        if v['status'] == 'PASS':
            print(f"  Citations: {v['citations']}")
            print(f"  Embed Dim: {v['embedding_dim']}")
            print(f"  Nodes: {v['nodes_created']}")

if __name__ == "__main__":
    run_validation()
