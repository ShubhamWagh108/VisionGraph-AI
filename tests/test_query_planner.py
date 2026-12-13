"""
tests.test_query_planner
========================
Comprehensive test suite verifying QueryPlanner accuracy, deterministic classification,
weight assignment, cost estimation, serialization, and <5ms execution speed.
"""

from __future__ import annotations

import time
import unittest

from app.retrieval.planner import QueryPlan, QueryPlanner
from app.retrieval.query_plan import QueryPlan as RootQueryPlan


class TestQueryPlanner(unittest.TestCase):
    def setUp(self):
        self.planner = QueryPlanner()

    def test_reexport(self):
        """Verify QueryPlan is accessible from both package locations."""
        self.assertIs(QueryPlan, RootQueryPlan)

    def test_semantic_search_default(self):
        plan = self.planner.plan("How do transformer models process positional encodings?")
        self.assertEqual(plan.query_type, "semantic_search")
        self.assertTrue(plan.vector_enabled)
        self.assertTrue(plan.bm25_enabled)
        self.assertFalse(plan.graph_enabled)
        self.assertEqual(plan.estimated_cost, "LOW")

    def test_entity_lookup(self):
        plan = self.planner.plan("Who is Satya Nadella?")
        self.assertEqual(plan.query_type, "entity_lookup")
        self.assertTrue(plan.vector_enabled)
        self.assertTrue(plan.graph_enabled)
        self.assertTrue(plan.bm25_enabled)
        self.assertGreaterEqual(plan.confidence, 0.85)

    def test_comparison(self):
        plan = self.planner.plan("Compare GPT-4 versus Claude 3 Opus benchmarks")
        self.assertEqual(plan.query_type, "comparison")
        self.assertTrue(plan.vector_enabled)
        self.assertTrue(plan.graph_enabled)
        self.assertEqual(plan.estimated_cost, "HIGH")

    def test_graph_reasoning(self):
        plan = self.planner.plan("What companies acquired OpenAI partners?")
        self.assertEqual(plan.query_type, "graph_reasoning")
        self.assertTrue(plan.graph_enabled)
        self.assertTrue(plan.graph_required)
        self.assertEqual(plan.estimated_cost, "HIGH")
        self.assertEqual(plan.weights["graph_weight"], 2.0)

    def test_table_lookup(self):
        plan = self.planner.plan("Show me the quarterly revenue table rows")
        self.assertEqual(plan.query_type, "table_lookup")
        self.assertFalse(plan.graph_enabled)
        self.assertGreaterEqual(plan.weights["table_weight"], 1.5)

    def test_visual_lookup(self):
        plan = self.planner.plan("Show me the architecture layout chart")
        self.assertEqual(plan.query_type, "visual_lookup")
        self.assertFalse(plan.graph_enabled)
        self.assertGreaterEqual(plan.weights["visual_weight"], 2.0)

    def test_summarization(self):
        plan = self.planner.plan("Summarize the uploaded resume highlights")
        self.assertEqual(plan.query_type, "summarization")
        self.assertTrue(plan.vector_enabled)
        self.assertTrue(plan.bm25_enabled)
        self.assertFalse(plan.graph_enabled)
        self.assertEqual(plan.estimated_cost, "MEDIUM")

    def test_keyword_search(self):
        plan = self.planner.plan("ERR_CONNECTION_REFUSED_104")
        self.assertEqual(plan.query_type, "keyword_search")
        self.assertFalse(plan.vector_enabled)
        self.assertTrue(plan.bm25_enabled)
        self.assertEqual(plan.estimated_cost, "LOW")

    def test_cost_estimation(self):
        plan_low = self.planner.plan("normal semantic query")
        plan_high = self.planner.plan("Analyze correlation trends across revenue metrics")
        self.assertEqual(plan_low.estimated_cost, "LOW")
        self.assertEqual(plan_high.estimated_cost, "HIGH")

    def test_weight_assignment_and_secondary_modifiers(self):
        """Verify comparison query containing visual terms boosts visual_weight."""
        plan = self.planner.plan("Compare the revenue chart for 2023 vs 2024")
        self.assertEqual(plan.query_type, "comparison")
        self.assertGreaterEqual(plan.weights["visual_weight"], 2.0)

    def test_graph_decision(self):
        plan_no = self.planner.plan("Summarize document")
        plan_yes = self.planner.plan("Find network connections between entities")
        self.assertFalse(plan_no.graph_enabled)
        self.assertTrue(plan_yes.graph_enabled)
        self.assertTrue(plan_yes.graph_required)

    def test_cacheable_decision(self):
        plan = self.planner.plan("Summarize resume")
        self.assertTrue(plan.cacheable)

    def test_confidence_scoring(self):
        plan = self.planner.plan("Compare X and Y")
        self.assertTrue(0.0 <= plan.confidence <= 1.0)
        self.assertGreaterEqual(plan.confidence, 0.90)

    def test_execution_plan_serialization(self):
        plan = self.planner.plan("Compare GPT4 and Claude")
        data = plan.to_dict()
        self.assertIsInstance(data, dict)
        self.assertEqual(data["query_type"], "comparison")

        restored = QueryPlan.from_dict(data)
        self.assertEqual(restored, plan)

    def test_performance_latency(self):
        """Verify QueryPlanner executes in <5ms."""
        t0 = time.perf_counter()
        for _ in range(50):
            self.planner.plan("Compare Microsoft and Apple revenue figures")
        total_ms = (time.perf_counter() - t0) * 1000
        avg_ms = total_ms / 50.0
        self.assertLess(avg_ms, 5.0, f"Average latency {avg_ms:.2f} ms exceeded 5 ms target.")


if __name__ == "__main__":
    unittest.main()
