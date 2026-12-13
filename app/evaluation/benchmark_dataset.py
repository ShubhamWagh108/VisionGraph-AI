"""
app.evaluation.benchmark_dataset
=================================
Manages benchmark datasets for evaluating the RAG pipeline.

Supports loading benchmarks from JSON or CSV.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class BenchmarkSample:
    """A single test case in a benchmark dataset."""
    question: str
    expected_answer: str = ""
    expected_entities: List[str] = field(default_factory=list)
    expected_citations: List[str] = field(default_factory=list)


class BenchmarkDataset:
    """Loads and holds a collection of benchmark samples."""

    def __init__(self, name: str, samples: List[BenchmarkSample]):
        self.name = name
        self.samples = samples

    @classmethod
    def load(cls, filepath: str | Path) -> BenchmarkDataset:
        """Load a benchmark dataset from a JSON or CSV file.
        
        CSV should have columns: question, expected_answer, expected_entities, expected_citations.
        (Lists in CSV can be comma-separated strings or JSON arrays).
        """
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"Benchmark file not found: {filepath}")

        samples = []
        if filepath.suffix.lower() == ".json":
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                for item in data:
                    samples.append(
                        BenchmarkSample(
                            question=item.get("question", ""),
                            expected_answer=item.get("expected_answer", ""),
                            expected_entities=item.get("expected_entities", []),
                            expected_citations=item.get("expected_citations", []),
                        )
                    )
        elif filepath.suffix.lower() == ".csv":
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    
                    def parse_list(val: str) -> List[str]:
                        if not val:
                            return []
                        val = val.strip()
                        if val.startswith("[") and val.endswith("]"):
                            try:
                                return json.loads(val)
                            except:
                                pass
                        return [x.strip() for x in val.split(",") if x.strip()]

                    samples.append(
                        BenchmarkSample(
                            question=row.get("question", ""),
                            expected_answer=row.get("expected_answer", ""),
                            expected_entities=parse_list(row.get("expected_entities", "")),
                            expected_citations=parse_list(row.get("expected_citations", "")),
                        )
                    )
        else:
            raise ValueError(f"Unsupported file format: {filepath.suffix}")

        log.info(f"Loaded benchmark dataset '{filepath.stem}' with {len(samples)} samples.")
        return cls(name=filepath.stem, samples=samples)
