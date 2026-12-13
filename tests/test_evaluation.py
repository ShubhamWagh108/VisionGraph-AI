"""
tests/test_evaluation.py
========================
Tests for the evaluation framework (Ragas, DeepEval wrappers, benchmark loading, reporting).
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.evaluation.benchmark_dataset import BenchmarkDataset, BenchmarkSample
from app.evaluation.evaluator import Evaluator
from app.evaluation.metrics import DeepEvalMetrics, RagasMetrics
from app.evaluation.reporting import EvaluationReport, QuestionResult


@pytest.fixture
def sample_dataset(tmp_path):
    data = [
        {
            "question": "What is Neo4j?",
            "expected_answer": "A graph database.",
            "expected_entities": ["Neo4j"],
            "expected_citations": ["Doc1"]
        }
    ]
    filepath = tmp_path / "test_bench.json"
    with open(filepath, "w") as f:
        json.dump(data, f)
    return filepath


class TestBenchmarkDataset:
    def test_load_json(self, sample_dataset):
        ds = BenchmarkDataset.load(sample_dataset)
        assert ds.name == "test_bench"
        assert len(ds.samples) == 1
        assert ds.samples[0].question == "What is Neo4j?"
        assert ds.samples[0].expected_answer == "A graph database."

    def test_load_invalid_extension(self, tmp_path):
        bad_file = tmp_path / "test.txt"
        bad_file.write_text("hello")
        with pytest.raises(ValueError, match="Unsupported file format"):
            BenchmarkDataset.load(bad_file)


class TestMetrics:
    @patch("app.evaluation.metrics._DEEPEVAL_AVAILABLE", False)
    def test_deepeval_not_installed(self):
        scores = DeepEvalMetrics.evaluate_single("Q", "A", ["ctx"])
        assert scores == {}

    @patch("app.evaluation.metrics._RAGAS_AVAILABLE", False)
    def test_ragas_not_installed(self):
        scores = RagasMetrics.evaluate_batch(["Q"], ["A"], [["ctx"]])
        assert scores == [{}]


class TestEvaluator:
    def test_evaluator_runs_graph(self):
        mock_graph = MagicMock()
        mock_graph.invoke.return_value = {
            "answer": "Graph DB",
            "retrieval_plan": "graph",
            "selected_tools": ["graph"],
            "fused_results": [{"source_chunk": "context text"}],
        }
        
        evaluator = Evaluator(rag_graph=mock_graph, ragas_metrics=False, deepeval_metrics=False)
        ds = BenchmarkDataset("test", [BenchmarkSample("What is Neo4j?")])
        
        report = evaluator.evaluate(ds)
        
        assert len(report.results) == 1
        res = report.results[0]
        assert res.actual_answer == "Graph DB"
        assert res.retrieval_plan == "graph"
        assert res.selected_tools == ["graph"]
        assert res.latency_ms > 0
        assert not res.error


class TestReporting:
    def test_json_export(self, tmp_path):
        res = QuestionResult(
            question="Q1", expected_answer="A1", actual_answer="A2",
            retrieval_plan="all", selected_tools=["vector"], latency_ms=10.0
        )
        report = EvaluationReport("test", "2024", {}, {"acc": 0.9}, [res])
        
        out_path = tmp_path / "out.json"
        report.to_json(out_path)
        
        assert out_path.exists()
        data = json.loads(out_path.read_text())
        assert data["dataset_name"] == "test"
        assert len(data["results"]) == 1

    def test_csv_export(self, tmp_path):
        res = QuestionResult(
            question="Q1", expected_answer="A1", actual_answer="A2",
            retrieval_plan="all", selected_tools=["vector"], latency_ms=10.0,
            deepeval_metrics={"hallucination": 0.1}
        )
        report = EvaluationReport("test", "2024", {}, {}, [res])
        
        out_path = tmp_path / "out.csv"
        report.to_csv(out_path)
        
        assert out_path.exists()
        text = out_path.read_text()
        assert "Q1" in text
        assert "deepeval_hallucination" in text
