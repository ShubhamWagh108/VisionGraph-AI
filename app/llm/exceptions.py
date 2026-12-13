"""
app.llm.exceptions
==================
Custom exceptions for LLM provider errors.
"""

class LLMProviderError(Exception):
    """Base exception for LLM provider failures."""
    pass


class GeminiGenerationError(LLMProviderError):
    """Raised when Google Gemini API generation fails."""
    pass
