"""
app.llm.gemini
==============
Google Gemini provider implementation using google-genai SDK.
"""
import time
from typing import Optional
from google import genai
from google.genai import types

from app.llm.base import BaseLLMProvider
from app.llm.config import get_llm_config
from app.llm.exceptions import GeminiGenerationError
from app.utils.logger import get_logger

log = get_logger(__name__)


class GeminiProvider(BaseLLMProvider):
    """Google Gemini LLM reasoning provider via google-genai SDK."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None) -> None:
        cfg = get_llm_config()
        key = api_key or cfg.google_api_key
        if not key:
            log.warning("GeminiProvider initialized without GOOGLE_API_KEY in environment.")
        self._client = genai.Client(api_key=key) if key else None
        self._model = model or cfg.gemini_model
        self._temperature = cfg.temperature

    def generate(
        self,
        query: str,
        context: str,
        system_prompt: str
    ) -> str:
        """Call Google Gemini API with system instructions and RAG context."""
        if not self._client:
            raise GeminiGenerationError("GOOGLE_API_KEY is missing or not configured in environment.")

        t0 = time.perf_counter()
        prompt = (
            f"CONTEXT:\n{context}\n\n"
            f"QUESTION: {query}\n\n"
            "Provide a comprehensive answer based on the context above. For each claim you make, cite the source using inline brackets like [1], [2]."
        )

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=self._temperature,
        )

        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=config,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000

            prompt_tokens = 0
            response_tokens = 0
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
                response_tokens = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

            finish_reason = "UNKNOWN"
            if hasattr(response, "candidates") and response.candidates and len(response.candidates) > 0:
                finish_reason = str(getattr(response.candidates[0], "finish_reason", "SUCCESS"))

            log.info(
                "LLM Generation Summary | Provider: Gemini | Model: %s | Latency: %.1f ms | Prompt Tokens: %d | Response Tokens: %d | Finish Reason: %s",
                self._model,
                elapsed_ms,
                prompt_tokens,
                response_tokens,
                finish_reason,
            )

            text = response.text
            if not text:
                raise GeminiGenerationError("Empty text response received from Gemini API.")
            return text.strip()

        except Exception as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            log.error("Gemini API generation failed (%.1f ms): %s", elapsed_ms, exc)
            if isinstance(exc, GeminiGenerationError):
                raise exc
            raise GeminiGenerationError(f"Gemini API error: {str(exc)}") from exc
