"""
app.vision.table_parser
=======================
Specific prompting logic for Tables.
"""

TABLE_PROMPT = """\
Analyze this table image.
Extract the following information:
1. TABLE CONTEXT (Main subject or title of the table)
2. KEY ROW ENTITIES (The primary subjects being compared or listed)
3. STRUCTURAL RELATIONSHIPS (How the row entities relate to the column attributes)

For each key row/subject as an entity, provide:
- name: Subject name
- type: TABLE_ROW (or more specific like PERSON, PRODUCT based on context)
- description: Summary of its key attributes from the columns.

For relationships between subjects, provide:
- source: Source entity
- target: Target entity
- type: COMPARED_TO, PART_OF, etc.
- description: Details from the table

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

class TableParser:
    @staticmethod
    def get_prompt() -> str:
        return TABLE_PROMPT
