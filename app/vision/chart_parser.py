"""
app.vision.chart_parser
=======================
Specific prompting logic for Charts and Graphs.
"""

CHART_PROMPT = """\
Analyze this chart or graph.
Extract the following information:
1. CHART METADATA (Title, X-axis, Y-axis, Legend items)
2. TRENDS & KEY METRICS (Highest points, lowest points, overall trend)

For the chart entity, provide:
- name: Chart title (or descriptive name)
- type: CHART
- description: Brief description of what the chart represents, including axes.

For data trends/metrics as entities, provide:
- name: Trend or metric name (e.g., "Peak Sales 2023", "Downward Trend Q4")
- type: METRIC or TREND
- description: The specific data point or trend observation.

For relationships between the chart and its metrics, provide:
- source: Chart title
- target: Trend/metric name
- type: SHOWS_METRIC or DISPLAYS_TREND
- description: How the metric relates to the chart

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

class ChartParser:
    @staticmethod
    def get_prompt() -> str:
        return CHART_PROMPT
