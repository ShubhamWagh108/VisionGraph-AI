"""
app.llm.config
==============
Configuration parameters for LLM providers read from environment (.env).
"""
import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass
class LLMConfig:
    provider: str = "gemini"
    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    temperature: float = 0.2


def get_llm_config() -> LLMConfig:
    """Retrieve LLM provider settings from environment variables."""
    return LLMConfig(
        provider=os.getenv("LLM_PROVIDER", "gemini").lower(),
        google_api_key=os.getenv("GOOGLE_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
    )
