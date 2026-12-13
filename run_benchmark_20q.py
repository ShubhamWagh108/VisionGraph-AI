import os
import logging
from app.evaluation.benchmark_dataset import BenchmarkDataset
from app.evaluation.evaluator import Evaluator
from app.workflows.rag_graph import build_rag_graph
from app.utils.config import get_config
from app.graph.graph_queries import GraphQueries
from app.embeddings.embedder import get_embedder
from neo4j import GraphDatabase

logging.basicConfig(level=logging.WARNING)

def _make_neo4j():
    cfg = get_config()
    driver = GraphDatabase.driver(cfg.neo4j_uri, auth=(cfg.neo4j_user, cfg.neo4j_password))
    return driver

def main():
    print("Starting Benchmark Evaluation (20 questions)...")
    driver = _make_neo4j()
    queries = GraphQueries(driver)
    embedder = get_embedder()
    
    import ollama
    class OllamaClientWrapper:
        def chat(self, model, messages):
            return ollama.chat(model=model, messages=messages)
    
    ollama_client = OllamaClientWrapper()
    
    graph = build_rag_graph(
        queries=queries,
        embedder=embedder,
        ollama_client=ollama_client,
        llm_model=get_config().llm_model,
    )
    
    # We use local Ollama
    evaluator = Evaluator(rag_graph=graph, ragas_metrics=True, deepeval_metrics=True, use_ollama=True)
    
    dataset = BenchmarkDataset.load("benchmark_20q.json")
    
    modes_to_test = ["vector", "bm25", "graph", "all"]
    print(f"Testing modes: {modes_to_test}")
    
    report = evaluator.evaluate(dataset, retrieval_modes=modes_to_test)
    
    report.to_json("benchmark_20q_results.json")
    report.to_csv("benchmark_20q_results.csv")
    report.to_markdown("benchmark_20q_results.md")
    
    print("\n--- Aggregate Metrics ---")
    for k, v in report.aggregate_metrics.items():
        print(f"{k}: {v:.4f}")
        
    print("\nBenchmark complete. Results saved to benchmark_20q_results.*")

if __name__ == "__main__":
    main()
