"""
app.vision.diagram_parser
=========================
Specific prompting logic for Architecture Diagrams and Flowcharts.
"""

from typing import Dict, Any

DIAGRAM_PROMPT = """\
Analyze this architecture diagram or flowchart.
Extract the following information:
1. KEY COMPONENTS (systems, databases, services, nodes)
2. CONNECTIONS & DATA FLOWS (arrows, directional links, dependencies)

For each component, provide:
- name: Component name
- type: e.g., DATABASE, SERVICE, GATEWAY, CLIENT
- description: Brief description of its role based on the diagram

For each connection, provide:
- source: Source component name
- target: Target component name
- type: Relationship type (e.g., CONNECTS_TO, SENDS_DATA_TO, DEPENDS_ON)
- description: Description of the connection or data flow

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

class DiagramParser:
    @staticmethod
    def get_prompt() -> str:
        return DIAGRAM_PROMPT
