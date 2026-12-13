"""
app.evaluation.evaluator
=========================
Orchestrates the evaluation of a RAG pipeline against a BenchmarkDataset.
"""

from __future__ import annotations

import datetime
import time
from typing import Any, Dict, List, Optional
import copy

from app.evaluation.benchmark_dataset import BenchmarkDataset
from app.evaluation.metrics import DeepEvalMetrics, RagasMetrics
from app.evaluation.reporting import EvaluationReport, QuestionResult
from app.utils.logger import get_logger

log = get_logger(__name__)


class Evaluator:
    """Evaluates a compiled LangGraph RAG workflow against a dataset."""

    def __init__(
        self,
        rag_graph: Any,
        ragas_metrics: bool = True,
        deepeval_metrics: bool = True,
        use_ollama: bool = True,
    ):
        """
        Args:
            rag_graph: A compiled LangGraph workflow from `build_rag_graph()`.
            ragas_metrics: Whether to compute RAGAS metrics.
            deepeval_metrics: Whether to compute DeepEval metrics.
            use_ollama: Whether to use local Ollama models instead of OpenAI.
        """
        self.rag_graph = rag_graph
        self.use_ragas = ragas_metrics
        self.use_deepeval = deepeval_metrics
        self.use_ollama = use_ollama

    def evaluate(self, dataset: BenchmarkDataset, retrieval_modes: List[str] = None) -> EvaluationReport:
        """Run the RAG graph on every sample in the dataset and compute metrics.
        
        Args:
            dataset: The benchmark dataset.
            retrieval_modes: List of retrieval modes to test (e.g., ["vector", "bm25", "graph", "all"]).
                             If not provided, defaults to ["all"].
        """
        if not retrieval_modes:
            retrieval_modes = ["all"]
            
        log.info(f"Starting evaluation on dataset '{dataset.name}' ({len(dataset.samples)} samples) across modes: {retrieval_modes}")
        
        results: List[QuestionResult] = []
        
        # We need to batch per retrieval mode for RAGAS
        for mode in retrieval_modes:
            log.info(f"--- Evaluating Retrieval Mode: {mode.upper()} ---")
            
            mode_results: List[QuestionResult] = []
            ragas_questions = []
            ragas_answers = []
            ragas_contexts = []
            ragas_ground_truths = []
            
            for i, sample in enumerate(dataset.samples):
                log.info(f"Sample {i+1}/{len(dataset.samples)} [{mode}]: {sample.question}")
                
                initial_state = {
                    "user_query": sample.question,
                    "retrieval_plan": mode,  # Force the retrieval plan
                    "query_type": "semantic_search", # Mock query type
                    "selected_tools": [],
                    "query_embedding": [],
                    "vector_results": [],
                    "bm25_results": [],
                    "graph_results": [],
                    "fused_results": [],
                    "context": "",
                    "source_map": {},
                    "answer": "",
                    "citations": [],
                    "execution_trace": [],
                    "latency_metrics": {},
                    "error": None,
                }
                
                t0 = time.perf_counter()
                error = None
                try:
                    final_state = self.rag_graph.invoke(initial_state, config={"recursion_limit": 25})
                except Exception as e:
                    final_state = initial_state
                    error = str(e)
                    log.error(f"Pipeline error on sample {i+1}: {e}")
                    
                latency_ms = (time.perf_counter() - t0) * 1000
                
                answer = final_state.get("answer", "")
                
                fused = final_state.get("fused_results", [])
                retrieval_context = [r.get("source_chunk", "") for r in fused if r.get("source_chunk")]
                
                q_result = QuestionResult(
                    question=sample.question,
                    expected_answer=sample.expected_answer,
                    actual_answer=answer,
                    retrieval_plan=final_state.get("retrieval_plan", mode),
                    selected_tools=final_state.get("selected_tools", [mode] if mode != "all" else ["vector", "bm25", "graph"]),
                    latency_ms=latency_ms,
                    error=error,
                )
                
                if self.use_deepeval and not error and answer:
                    try:
                        q_result.deepeval_metrics = DeepEvalMetrics.evaluate_single(
                            question=sample.question,
                            actual_output=answer,
                            retrieval_context=retrieval_context,
                            expected_output=sample.expected_answer if sample.expected_answer else None,
                            expected_citations=sample.expected_citations if sample.expected_citations else None,
                            use_ollama=self.use_ollama
                        )
                    except Exception as e:
                        log.error(f"DeepEval failed for question '{sample.question}': {e}")
                        q_result.error = f"DeepEval Error: {e}"
                    
                mode_results.append(q_result)
                
                if self.use_ragas and not error and answer:
                    ragas_questions.append(sample.question)
                    ragas_answers.append(answer)
                    ragas_contexts.append(retrieval_context)
                    if sample.expected_answer:
                        ragas_ground_truths.append([sample.expected_answer])
                    else:
                        ragas_ground_truths.append([])

            # Run RAGAS batch for this mode
            if self.use_ragas and ragas_questions:
                try:
                    ragas_per_question = RagasMetrics.evaluate_batch(
                        questions=ragas_questions,
                        answers=ragas_answers,
                        contexts=ragas_contexts,
                        ground_truths=ragas_ground_truths if any(ragas_ground_truths) else None,
                        use_ollama=self.use_ollama
                    )
                    
                    # Map back to QuestionResults
                    valid_idx = 0
                    for res in mode_results:
                        if not res.error and res.actual_answer:
                            res.ragas_metrics = ragas_per_question[valid_idx]
                            valid_idx += 1
                except Exception as e:
                    log.error(f"RAGAS batch evaluation failed for mode '{mode}': {e}")
                    for res in mode_results:
                        if not res.error:
                            res.error = f"Ragas Error: {e}"
                            
            results.extend(mode_results)

        # 3. Aggregate metrics across ALL results
        aggregate_metrics = {}
        
        if results:
            aggregate_metrics["avg_latency_ms"] = sum(r.latency_ms for r in results) / len(results)
            
        if self.use_deepeval:
            de_keys = set()
            for r in results:
                de_keys.update(r.deepeval_metrics.keys())
            for key in de_keys:
                vals = [r.deepeval_metrics[key] for r in results if key in r.deepeval_metrics]
                if vals:
                    aggregate_metrics[f"deepeval_avg_{key}"] = sum(vals) / len(vals)
                    
        if self.use_ragas:
            ragas_keys = set()
            for r in results:
                ragas_keys.update(r.ragas_metrics.keys())
            for key in ragas_keys:
                vals = [r.ragas_metrics[key] for r in results if key in r.ragas_metrics]
                if vals:
                    aggregate_metrics[f"ragas_avg_{key}"] = sum(vals) / len(vals)

        timestamp = datetime.datetime.now().isoformat()
        
        report = EvaluationReport(
            dataset_name=dataset.name,
            timestamp=timestamp,
            configuration={"ragas": self.use_ragas, "deepeval": self.use_deepeval, "ollama": self.use_ollama, "modes": retrieval_modes},
            aggregate_metrics=aggregate_metrics,
            results=results,
        )
        
        return report
