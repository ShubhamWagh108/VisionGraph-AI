"""
app.llm.factory
===============
Factory for creating and managing LLM reasoning providers.
"""
from typing import Dict, Type, Optional
from app.llm.base import BaseLLMProvider
from app.llm.gemini import GeminiProvider
from app.llm.config import get_llm_config


class LLMFactory:
    """Factory creating singleton or new provider instances based on configuration."""

    _providers: Dict[str, Type[BaseLLMProvider]] = {
        "gemini": GeminiProvider,
    }
    _instance: Optional[BaseLLMProvider] = None

    @classmethod
    def register_provider(cls, name: str, provider_cls: Type[BaseLLMProvider]) -> None:
        """Register an extensible future provider (e.g. OpenAI, Anthropic, Ollama)."""
        cls._providers[name.lower()] = provider_cls

    @classmethod
    def get(cls, provider_name: Optional[str] = None, force_new: bool = False) -> BaseLLMProvider:
        """Retrieve the active LLM provider instance."""
        if cls._instance is not None and not force_new and provider_name is None:
            return cls._instance

        cfg = get_llm_config()
        name = (provider_name or cfg.provider).lower()

        if name not in cls._providers:
            name = "gemini"

        provider_cls = cls._providers[name]
        instance = provider_cls()
        if not force_new and provider_name is None:
            cls._instance = instance
        return instance
