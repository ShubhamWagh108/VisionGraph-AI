"""
app.agents.reasoning_agent
============================
LangGraph reasoning node that delegates LLM generation to the provider factory
(e.g., GeminiProvider) and verifies citations via ``CitationVerifier``.
"""

from __future__ import annotations

import dataclasses
import time
from typing import Any, Dict, List

from app.generation.citation_verifier import CitationVerifier
from app.llm import LLMFactory
from app.retrieval.retrieval_service import RetrievalService
from app.utils.logger import get_logger

log = get_logger(__name__)


class ReasoningAgent:
    """Generates a cited answer from the assembled context via LLM abstraction.

    Args:
        generator: Optional legacy parameter preserved for backwards compatibility
                   with existing RAG graph builder signatures.
    """

    def __init__(self, generator: Any = None) -> None:
        self._generator = generator
        self._verifier = CitationVerifier()

    def generate(self, state: Dict) -> Dict:
        """Read context from state, call LLM provider, verify citations.

        Args:
            state: Current :class:`RAGState` dict.

        Returns:
            Partial state update:
              ``answer``, ``citations``, ``execution_trace``,
              ``latency_metrics``.
        """
        t0 = time.perf_counter()

        context = state.get("context", "")
        source_map = state.get("source_map", {})
        query = state.get("user_query", "")

        if not context or not source_map:
            elapsed = (time.perf_counter() - t0) * 1000
            trace = (
                "❌ ReasoningAgent: no context available — "
                "skipping LLM generation"
            )
            log.warning("ReasoningAgent: empty context or source_map — skipping")
            return {
                "answer": (
                    "I couldn't find relevant information in the knowledge graph."
                ),
                "citations": [],
                "execution_trace": [trace],
                "latency_metrics": {"reasoning_node": elapsed},
            }

        # ── LLM call via Provider Abstraction ─────────────────────────────
        try:
            provider = LLMFactory.get()
            system_prompt = (
                "You are an intelligent Enterprise RAG Reasoning Assistant. "
                "Synthesize a clear, comprehensive, and accurate answer based strictly on the provided knowledge graph context. "
                "IMPORTANT: For every factual claim or data point you mention, cite the source using inline bracket notation like [1], [2]."
            )
            answer = provider.generate(
                query=query,
                context=context,
                system_prompt=system_prompt,
            )
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000
            log.warning("ReasoningAgent: LLM call failed (%s) — returning fallback context", exc)
            lines = []
            for key, src in source_map.items():
                chunk_text = src.get("text") or src.get("description") or ""
                doc = src.get("document") or "Document"
                if chunk_text:
                    lines.append(f"**From {doc}:**\n{chunk_text}")
            if lines:
                answer = (
                    f"Based on your uploaded document, here is the relevant information:\n\n"
                    + "\n\n---\n\n".join(lines[:5])
                )
            else:
                answer = f"Your question was: '{query}'. The AI reasoning layer returned an error: {exc}"
            return {
                "answer": answer,
                "citations": [],
                "execution_trace": [
                    f"⚠️ ReasoningAgent: LLM provider failed ({exc}) — returned raw chunk content ({len(lines)} passages)"
                ],
                "latency_metrics": {"reasoning_node": elapsed},
            }

        # ── Citation verification ─────────────────────────────────────────
        citations = self._verifier.verify(answer, source_map)
        citation_dicts = [dataclasses.asdict(c) for c in citations]

        elapsed = (time.perf_counter() - t0) * 1000
        trace = (
            f"🤖 ReasoningAgent: generated {len(answer)} chars | "
            f"{len(citations)} citations verified | "
            f"latency={elapsed:.0f} ms"
        )
        log.info(
            "ReasoningAgent: answer=%d chars, citations=%d (%.0f ms)",
            len(answer), len(citations), elapsed,
        )

        return {
            "answer": answer,
            "citations": citation_dicts,
            "execution_trace": [
                "Provider:\nGemini",
                trace,
            ],
            "latency_metrics": {"reasoning_node": elapsed},
        }

    @staticmethod
    def build_context(source_map: Dict[str, Dict]) -> str:
        """Render source_map as the numbered context string for the LLM."""
        return RetrievalService.build_context_text(source_map)
