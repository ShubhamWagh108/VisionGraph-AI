import json
import logging
from app.evaluation.benchmark_dataset import BenchmarkDataset, BenchmarkSample
from app.evaluation.evaluator import Evaluator
from app.workflows.rag_graph import build_rag_graph
from app.utils.config import get_config
from app.graph.graph_queries import GraphQueries
from app.embeddings.embedder import get_embedder
from neo4j import GraphDatabase
import ollama

logging.basicConfig(level=logging.INFO)

def _make_neo4j():
    cfg = get_config()
    driver = GraphDatabase.driver(cfg.neo4j_uri, auth=(cfg.neo4j_user, cfg.neo4j_password))
    return driver

def main():
    print("Running E2E Test...")
    driver = _make_neo4j()
    queries = GraphQueries(driver)
    embedder = get_embedder()
    
    import ollama
    class OllamaClientMock:
        def chat(self, model, messages):
            return ollama.chat(model=model, messages=messages)
    
    ollama_client = OllamaClientMock()
    
    graph = build_rag_graph(
        queries=queries,
        embedder=embedder,
        ollama_client=ollama_client,
        llm_model=get_config().llm_model,
    )
    
    evaluator = Evaluator(rag_graph=graph, ragas_metrics=True, deepeval_metrics=True)
    
    sample = BenchmarkSample(
        question="Who created LangGraph?",
        expected_answer="LangGraph was created by Harrison Chase and the LangChain team.",
        expected_entities=["LangGraph", "LangChain"],
        expected_citations=["LangGraph documentation"]
    )
    
    dataset = BenchmarkDataset("E2E Test", [sample])
    
    report = evaluator.evaluate(dataset)
    
    res = report.results[0]
    
    print("\n\n--- RESULTS ---")
    print(f"Question: {res.question}")
    print(f"Generated Answer: {res.actual_answer}")
    print(f"RAGAS: {res.ragas_metrics}")
    print(f"DeepEval: {res.deepeval_metrics}")
    print(f"Error: {res.error}")

if __name__ == "__main__":
    main()
