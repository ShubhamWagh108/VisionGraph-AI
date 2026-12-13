"""
app.evaluation.metrics
=======================
Wrappers for RAGAS and DeepEval metrics.

Integrates with the RAG pipeline output to compute standard evaluation metrics.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Any
import warnings

# RAGAS
from datasets import Dataset
try:
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        answer_relevancy,
        context_precision,
        context_recall,
    )
    from langchain_community.chat_models import ChatOllama
    from langchain_community.embeddings import OllamaEmbeddings
    from ragas.llms import LangchainLLMWrapper
    from ragas.embeddings import LangchainEmbeddingsWrapper
    _RAGAS_AVAILABLE = True
except ImportError:
    _RAGAS_AVAILABLE = False

# DeepEval
try:
    from deepeval.metrics import HallucinationMetric, AnswerCorrectnessMetric, GEval
    from deepeval.test_case import LLMTestCase, LLMTestCaseParams
    from deepeval.models import DeepEvalBaseLLM
    import ollama
    _DEEPEVAL_AVAILABLE = True
except ImportError:
    _DEEPEVAL_AVAILABLE = False

from app.utils.logger import get_logger
from app.utils.config import get_config

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Custom DeepEval Ollama Wrapper
# ---------------------------------------------------------------------------
if _DEEPEVAL_AVAILABLE:
    class OllamaDeepEval(DeepEvalBaseLLM):
        """Custom LLM wrapper for DeepEval using Ollama."""
        def __init__(self, model_name: str):
            self.model_name = model_name

        def load_model(self):
            return self.model_name

        def generate(self, prompt: str) -> str:
            response = ollama.chat(model=self.model_name, messages=[{"role": "user", "content": prompt}])
            return response['message']['content']

        async def a_generate(self, prompt: str) -> str:
            return self.generate(prompt)
            
        def get_model_name(self):
            return self.model_name

# ---------------------------------------------------------------------------
# Metrics Wrappers
# ---------------------------------------------------------------------------

class RagasMetrics:
    """Wrapper to compute RAGAS metrics for a batch of results."""

    @staticmethod
    def evaluate_batch(
        questions: List[str],
        answers: List[str],
        contexts: List[List[str]],
        ground_truths: List[List[str]] = None,
        use_ollama: bool = True,
    ) -> List[Dict[str, float]]:
        """Compute Faithfulness, Answer Relevancy, Context Precision/Recall.
        
        Args:
            questions: List of user queries.
            answers: List of generated answers.
            contexts: List of lists, where each inner list contains context strings.
            ground_truths: Optional list of lists containing expected answers.
            use_ollama: If True, uses local Ollama instead of OpenAI.
            
        Returns:
            List of dicts containing per-question metrics.
        """
        if not _RAGAS_AVAILABLE:
            warnings.warn("RAGAS not installed. Skipping metrics.")
            return [{}] * len(questions)

        data = {
            "question": questions,
            "answer": answers,
            "contexts": contexts,
        }
        
        metrics = [faithfulness, answer_relevancy, context_precision]
        
        if ground_truths and any(ground_truths):
            data["ground_truth"] = ground_truths
            metrics.append(context_recall)

        dataset = Dataset.from_dict(data)
        
        llm = None
        embeddings = None
        
        if use_ollama:
            cfg = get_config()
            log.info(f"RAGAS using local Ollama model: {cfg.llm_model}")
            ollama_llm = ChatOllama(model=cfg.llm_model, base_url=cfg.ollama_host)
            # Use mxbai-embed-large or nomic-embed-text for embeddings
            ollama_emb = OllamaEmbeddings(model="nomic-embed-text", base_url=cfg.ollama_host) 
            llm = LangchainLLMWrapper(ollama_llm)
            embeddings = LangchainEmbeddingsWrapper(ollama_emb)
        else:
            if not os.environ.get("OPENAI_API_KEY"):
                warnings.warn("OPENAI_API_KEY not set for RAGAS. This will likely fail.")
                
        log.info("Running RAGAS batch evaluation...")
        
        # We do not catch exceptions silently. If it fails, let it crash the run or be caught by evaluator.
        result = evaluate(dataset, metrics=metrics, llm=llm, embeddings=embeddings)
        
        # Extract per-question data from the dataset
        df = result.to_pandas()
        metric_names = [m.name for m in metrics]
        
        per_question_results = []
        for _, row in df.iterrows():
            q_res = {}
            for m in metric_names:
                q_res[m] = row.get(m, 0.0)
            per_question_results.append(q_res)
            
        return per_question_results


class DeepEvalMetrics:
    """Wrapper to compute DeepEval metrics for a single test case."""

    @staticmethod
    def evaluate_single(
        question: str,
        actual_output: str,
        retrieval_context: List[str],
        expected_output: Optional[str] = None,
        expected_citations: Optional[List[str]] = None,
        use_ollama: bool = True,
    ) -> Dict[str, float]:
        """Compute Hallucination, Correctness, and Citation Quality.
        
        Args:
            question: User query.
            actual_output: Generated answer.
            retrieval_context: List of context strings.
            expected_output: Expected answer for correctness metric.
            expected_citations: Expected citations.
            use_ollama: If True, uses local Ollama instead of OpenAI.
            
        Returns:
            Dict mapping metric name to score (0-1).
        """
        if not _DEEPEVAL_AVAILABLE:
            warnings.warn("DeepEval not installed. Skipping metrics.")
            return {}

        test_case = LLMTestCase(
            input=question,
            actual_output=actual_output,
            context=retrieval_context,
            expected_output=expected_output if expected_output else "",
        )

        custom_model = None
        if use_ollama:
            cfg = get_config()
            log.info(f"DeepEval using local Ollama model: {cfg.llm_model}")
            custom_model = OllamaDeepEval(model_name=cfg.llm_model)
        else:
            if not os.environ.get("OPENAI_API_KEY"):
                 warnings.warn("OPENAI_API_KEY not set for DeepEval. This will likely fail.")

        scores = {}
        
        # 1. Hallucination Metric
        log.debug("Running DeepEval HallucinationMetric...")
        hallucination_metric = HallucinationMetric(threshold=0.5, model=custom_model)
        hallucination_metric.measure(test_case)
        scores["hallucination"] = hallucination_metric.score

        # 2. Answer Correctness Metric
        if expected_output:
            log.debug("Running DeepEval AnswerCorrectnessMetric...")
            correctness_metric = AnswerCorrectnessMetric(threshold=0.5, model=custom_model)
            correctness_metric.measure(test_case)
            scores["answer_correctness"] = correctness_metric.score
            
        # 3. Citation Quality via GEval
        if expected_citations:
            log.debug("Running DeepEval Citation Quality GEval...")
            citation_metric = GEval(
                name="Citation Quality",
                criteria="Determine if the actual output includes citations that correctly map to the provided expected citations.",
                evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT],
                model=custom_model,
                threshold=0.5
            )
            # repurpose expected_output field for expected citations in GEval
            cit_test_case = LLMTestCase(
                input=question,
                actual_output=actual_output,
                expected_output=", ".join(expected_citations)
            )
            citation_metric.measure(cit_test_case)
            scores["citation_quality"] = citation_metric.score

        return scores
