import os
from typing import List

from app.models.document_chunk import DocumentChunk
from app.ingestion.pdf_loader import PDFLoader
from app.ingestion.docx_loader import DOCXLoader
from app.ingestion.pptx_loader import PPTXLoader
from app.ingestion.excel_loader import ExcelLoader
from app.ingestion.image_loader import ImageLoader

def print_chunks(filename: str, chunks: List[DocumentChunk]):
    print(f"\\n{'='*50}")
    print(f"FILE: {filename}")
    print(f"Total Chunks: {len(chunks)}")
    if chunks:
        print(f"Sample Chunk Metadata: {chunks[0].metadata}")
        print(f"Sample Citation Section: {chunks[0].section_name}")
        
    if "png" in filename.lower():
        print("\\n--- IMAGE OCR CONTENT ---")
        if chunks:
            print(chunks[0].content)
        else:
            print("NO TEXT EXTRACTED (Requires Tesseract)")
    print(f"{'='*50}")

def test_loaders():
    with open("large_report.pdf", "rb") as f:
        chunks = PDFLoader.load(f.read(), "large_report.pdf")
        print_chunks("large_report.pdf", chunks)
        
    with open("large_presentation.pptx", "rb") as f:
        chunks = PPTXLoader.load(f.read(), "large_presentation.pptx")
        print_chunks("large_presentation.pptx", chunks)
        
    with open("multi_sheet.xlsx", "rb") as f:
        chunks = ExcelLoader.load(f.read(), "multi_sheet.xlsx")
        print_chunks("multi_sheet.xlsx", chunks)
        
    with open("detailed_spec.docx", "rb") as f:
        chunks = DOCXLoader.load(f.read(), "detailed_spec.docx")
        print_chunks("detailed_spec.docx", chunks)
        
    with open("architecture_diagram.png", "rb") as f:
        chunks = ImageLoader.load(f.read(), "architecture_diagram.png")
        print_chunks("architecture_diagram.png", chunks)

if __name__ == "__main__":
    test_loaders()
