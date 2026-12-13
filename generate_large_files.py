import os
import io
from typing import Dict
from PIL import Image, ImageDraw, ImageFont

def generate_large_files():
    # 1. 30+ Page PDF
    import fitz
    pdf = fitz.open()
    for i in range(32):
        page = pdf.new_page()
        page.insert_text((50, 50), f"This is page {i+1} of a 32-page corporate report. It details Q{i%4+1} revenue streams.")
    pdf.save("large_report.pdf")
    pdf.close()
    
    # 2. 10+ Slide PPTX
    from pptx import Presentation
    prs = Presentation()
    for i in range(12):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = f"Slide {i+1}"
        slide.placeholders[1].text = f"Architecture point {i+1}: Data flows from ingestion to Neo4j."
    prs.save("large_presentation.pptx")
    
    # 3. Multi-sheet XLSX
    import pandas as pd
    with pd.ExcelWriter('multi_sheet.xlsx') as writer:
        pd.DataFrame({'ID': range(100), 'Value': [x*2 for x in range(100)]}).to_excel(writer, sheet_name='Sheet1', index=False)
        pd.DataFrame({'Name': ['Alice', 'Bob', 'Charlie'], 'Role': ['Engineer', 'Manager', 'CEO']}).to_excel(writer, sheet_name='Sheet2', index=False)
        pd.DataFrame({'Metric': ['A', 'B'], 'Score': [99, 88]}).to_excel(writer, sheet_name='Summary', index=False)

    # 4. DOCX
    import docx
    doc = docx.Document()
    for i in range(5):
        doc.add_heading(f'Section {i+1}', level=1)
        doc.add_paragraph(f'This is a substantial paragraph for section {i+1}. ' * 20)
    doc.save("detailed_spec.docx")
    
    # 5. Architecture Diagram Image
    img = Image.new('RGB', (800, 600), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    # Draw some boxes simulating architecture
    d.rectangle([50, 50, 200, 150], outline=(0,0,0), width=3)
    d.text((80, 90), "API Gateway", fill=(0,0,0))
    d.rectangle([300, 50, 450, 150], outline=(0,0,0), width=3)
    d.text((330, 90), "Load Balancer", fill=(0,0,0))
    d.rectangle([550, 50, 700, 150], outline=(0,0,0), width=3)
    d.text((580, 90), "Neo4j Cluster", fill=(0,0,0))
    # Draw arrows
    d.line([200, 100, 300, 100], fill=(0,0,0), width=2)
    d.line([450, 100, 550, 100], fill=(0,0,0), width=2)
    img.save("architecture_diagram.png")
    
    print("Large files generated successfully.")
    
if __name__ == "__main__":
    generate_large_files()
