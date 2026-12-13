"""
app.retrieval.planner.patterns
==============================
Precompiled regular expressions and lexical patterns for fast (<5ms) query classification.
Avoids hardcoding inside rule evaluation loops.
"""

import re
from typing import Dict, Pattern

# Modality & lookup indicators
VISUAL_PATTERN: Pattern[str] = re.compile(
    r"\b(chart|diagram|figure|image|visual|layout|photo|picture|illustration|plot)\b",
    re.IGNORECASE,
)

TABLE_PATTERN: Pattern[str] = re.compile(
    r"\b(table|tabular|row|rows|column|columns|spreadsheet|grid|matrix)\b",
    re.IGNORECASE,
)

# Intent classification patterns
COMPARISON_PATTERN: Pattern[str] = re.compile(
    r"\b(compare|comparison|versus|vs\.?|differ|difference|differences|distinguish|better|worse)\b",
    re.IGNORECASE,
)

SUMMARIZATION_PATTERN: Pattern[str] = re.compile(
    r"\b(summarize|summary|summarise|overview|brief|tl;dr|recap|outline|key points|main points)\b",
    re.IGNORECASE,
)

GRAPH_REASONING_PATTERN: Pattern[str] = re.compile(
    r"\b(connect|connection|connections|relationship|relationships|interact|partner|partners|acquired|acquisition|collaborate|depend|dependency|path between|linked to|network|subsidiary)\b",
    re.IGNORECASE,
)

ANALYTICAL_PATTERN: Pattern[str] = re.compile(
    r"\b(analyze|analysis|trend|trends|correlation|statistics|breakdown|growth|metric|metrics|revenue|profit|margin)\b",
    re.IGNORECASE,
)

ENTITY_LOOKUP_PATTERN: Pattern[str] = re.compile(
    r"^(who is|what is|where is|define|who are|what are|describe)\b",
    re.IGNORECASE,
)

EXPLORATORY_PATTERN: Pattern[str] = re.compile(
    r"\b(tell me about|explore|explore about|anything about|developments in|everything on|background on)\b",
    re.IGNORECASE,
)

KEYWORD_SEARCH_PATTERN: Pattern[str] = re.compile(
    r"(\b[A-Z0-9_-]{5,}\b|\bERR[_-]|\bID[_-]|\bSKU[_-]|\bCODE[_-]|^[A-Z0-9_-]+$)",  # Technical IDs, error codes
)

# Registry mapping query type names to compiled patterns
QUERY_TYPE_PATTERNS: Dict[str, Pattern[str]] = {
    "comparison": COMPARISON_PATTERN,
    "summarization": SUMMARIZATION_PATTERN,
    "graph_reasoning": GRAPH_REASONING_PATTERN,
    "visual_lookup": VISUAL_PATTERN,
    "table_lookup": TABLE_PATTERN,
    "entity_lookup": ENTITY_LOOKUP_PATTERN,
    "analytical": ANALYTICAL_PATTERN,
    "exploratory": EXPLORATORY_PATTERN,
    "keyword_search": KEYWORD_SEARCH_PATTERN,
}
