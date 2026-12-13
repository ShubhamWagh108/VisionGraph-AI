"""
app.llm.base
============
Abstract Base Class defining the standard interface for LLM Reasoning Providers.
"""
from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    """Abstract base class for all reasoning LLM providers."""

    @abstractmethod
    def generate(
        self,
        query: str,
        context: str,
        system_prompt: str
    ) -> str:
        """Generate reasoning synthesis from query and assembled RAG context.

        Args:
            query: User query string.
            context: Formatted context passages retrieved from hybrid search.
            system_prompt: System instructions guiding the generation behavior.

        Returns:
            Generated text string with citations.
        """
        ...
