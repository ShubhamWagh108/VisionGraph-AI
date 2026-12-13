"""
app.evaluation.reporting
=========================
Handles the generation of evaluation reports in JSON, CSV, and Markdown.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from app.utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class QuestionResult:
    """Stores the evaluation result for a single benchmark question."""
    question: str
    expected_answer: str
    actual_answer: str
    retrieval_plan: str
    selected_tools: List[str]
    latency_ms: float
    ragas_metrics: Dict[str, float] = field(default_factory=dict)
    deepeval_metrics: Dict[str, float] = field(default_factory=dict)
    custom_metrics: Dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class EvaluationReport:
    """Stores the full results of an evaluation run."""
    dataset_name: str
    timestamp: str
    configuration: Dict[str, Any]
    aggregate_metrics: Dict[str, float]
    results: List[QuestionResult]

    def to_json(self, filepath: str | Path) -> None:
        """Export report to JSON."""
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)
        log.info(f"JSON report saved to {filepath}")

    def to_csv(self, filepath: str | Path) -> None:
        """Export question-level results to CSV."""
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        if not self.results:
            log.warning("No results to save to CSV.")
            return

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            
            # Header
            header = [
                "question",
                "expected_answer",
                "actual_answer",
                "retrieval_plan",
                "selected_tools",
                "latency_ms",
                "error",
            ]
            
            # Collect all dynamic metric keys
            ragas_keys = set()
            deepeval_keys = set()
            for r in self.results:
                ragas_keys.update(r.ragas_metrics.keys())
                deepeval_keys.update(r.deepeval_metrics.keys())
                
            ragas_keys = sorted(list(ragas_keys))
            deepeval_keys = sorted(list(deepeval_keys))
            
            header.extend([f"ragas_{k}" for k in ragas_keys])
            header.extend([f"deepeval_{k}" for k in deepeval_keys])
            
            writer.writerow(header)
            
            # Rows
            for r in self.results:
                row = [
                    r.question,
                    r.expected_answer,
                    r.actual_answer,
                    r.retrieval_plan,
                    ",".join(r.selected_tools),
                    f"{r.latency_ms:.1f}",
                    r.error or "",
                ]
                for k in ragas_keys:
                    row.append(r.ragas_metrics.get(k, ""))
                for k in deepeval_keys:
                    row.append(r.deepeval_metrics.get(k, ""))
                writer.writerow(row)
                
        log.info(f"CSV report saved to {filepath}")

    def to_markdown(self, filepath: str | Path) -> None:
        """Export report to Markdown."""
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        lines = [
            f"# Evaluation Report: {self.dataset_name}",
            f"**Date:** {self.timestamp}",
            "",
            "## Configuration",
        ]
        for k, v in self.configuration.items():
            lines.append(f"- **{k}:** {v}")
            
        lines.extend(["", "## Aggregate Metrics"])
        for k, v in self.aggregate_metrics.items():
            lines.append(f"- **{k}:** {v:.4f}")
            
        lines.extend(["", "## Detailed Results"])
        for i, r in enumerate(self.results, 1):
            lines.append(f"### Q{i}: {r.question}")
            lines.append(f"**Expected:** {r.expected_answer}")
            lines.append(f"**Actual:** {r.actual_answer}")
            lines.append(f"- **Plan:** {r.retrieval_plan}")
            lines.append(f"- **Tools:** {', '.join(r.selected_tools)}")
            lines.append(f"- **Latency:** {r.latency_ms:.1f} ms")
            if r.error:
                lines.append(f"- **Error:** {r.error}")
            if r.ragas_metrics:
                lines.append("- **RAGAS:** " + ", ".join(f"{k}={v:.2f}" for k,v in r.ragas_metrics.items()))
            if r.deepeval_metrics:
                lines.append("- **DeepEval:** " + ", ".join(f"{k}={v:.2f}" for k,v in r.deepeval_metrics.items()))
            lines.append("")
            
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        log.info(f"Markdown report saved to {filepath}")
