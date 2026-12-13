"""
app.generation.answer_generator
=================================
LLM answer generation from assembled context.

Responsible only for calling the LLM and returning the raw answer string.
Citation extraction is handled separately by ``CitationVerifier``.
"""

from __future__ import annotations

from ollama import Client as OllamaClient

from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()

_ANSWER_PROMPT_TEMPLATE = """\
Based on the following knowledge graph context, answer the question.
IMPORTANT: For each claim you make, cite the source using [N] notation.

CONTEXT:
{context}

QUESTION: {query}

Provide a comprehensive answer with inline citations [1], [2], etc. for each claim.
"""


class AnswerGenerator:
    """Generates a cited answer from context using an Ollama LLM.

    Args:
        ollama_client: Configured :class:`OllamaClient`.
        model:         Ollama model name (e.g. "llama3.2").
    """

    def __init__(self, ollama_client: OllamaClient, model: str) -> None:
        self._client = ollama_client
        self._model = model

    def generate(self, query: str, context_text: str) -> str:
        """Call the LLM with the assembled context and return the raw answer.

        The prompt instructs the model to use [N] inline citations.
        Parsing those citations is delegated to :class:`CitationVerifier`.

        Args:
            query:        User's original question.
            context_text: Numbered context string ("[1] EntityA: desc...").

        Returns:
            Raw answer string from the LLM (may contain [N] markers).

        Raises:
            Exception: Re-raises any Ollama communication error.
        """
        prompt = _ANSWER_PROMPT_TEMPLATE.format(
            context=context_text, query=query
        )
        log.debug("Calling LLM '%s' for answer generation", self._model)
        response = self._client.chat(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
        )
        answer: str = response["message"]["content"]
        log.info("Answer generated (%d chars)", len(answer))
        return answer
