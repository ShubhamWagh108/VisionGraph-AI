"""
app.vision.image_reasoner
=========================
Wrapper for Ollama to handle vision-based classification and prompting.
"""

from typing import Tuple
from ollama import Client as OllamaClient
from app.utils.logger import get_logger

from app.vision.diagram_parser import DiagramParser
from app.vision.chart_parser import ChartParser
from app.vision.table_parser import TableParser

log = get_logger(__name__)

CLASSIFICATION_PROMPT = """\
Analyze this image and classify it into exactly one of the following categories:
- ARCHITECTURE_DIAGRAM (or Flowchart)
- CHART (or Graph)
- TABLE
- GENERAL (anything else)

Respond ONLY with the category name, nothing else.
"""

GENERAL_PROMPT = """\
Analyze this image.
Extract the following information:
1. KEY ENTITIES (people, objects, locations, concepts)
2. RELATIONSHIPS (how they interact or relate in the image)

For each entity, provide:
- name: Entity name
- type: Category (PERSON, OBJECT, LOCATION, CONCEPT)
- description: Brief description based on the image

For each relationship, provide:
- source: Source entity name
- target: Target entity name
- type: Relationship type (e.g., CONTAINS, NEXT_TO, SHOWS)
- description: Description of how they relate

Respond ONLY in valid JSON format:
{
  "entities": [
    {"name": "...", "type": "...", "description": "..."}
  ],
  "relationships": [
    {"source": "...", "target": "...", "type": "...", "description": "..."}
  ]
}
"""

class ImageReasoner:
    def __init__(self, ollama_client: OllamaClient, vision_model: str):
        self.client = ollama_client
        self.vision_model = vision_model

    def classify_image(self, b64_image: str) -> str:
        """Determines the type of image using the vision model."""
        try:
            response = self.client.chat(
                model=self.vision_model,
                messages=[{
                    "role": "user",
                    "content": CLASSIFICATION_PROMPT,
                    "images": [b64_image]
                }]
            )
            category = response["message"]["content"].strip().upper()
            
            for valid in ["ARCHITECTURE_DIAGRAM", "CHART", "TABLE", "GENERAL"]:
                if valid in category:
                    return valid
                    
            return "GENERAL"
        except Exception as e:
            log.warning(f"Image classification failed: {e}. Defaulting to GENERAL.")
            return "GENERAL"

    def get_prompt_for_category(self, category: str) -> str:
        if category == "ARCHITECTURE_DIAGRAM":
            return DiagramParser.get_prompt()
        elif category == "CHART":
            return ChartParser.get_prompt()
        elif category == "TABLE":
            return TableParser.get_prompt()
        else:
            return GENERAL_PROMPT
