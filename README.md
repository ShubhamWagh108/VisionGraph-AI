# 🧠 Knowledge Intelligence Platform

A **production-grade Knowledge Graph RAG** system that combines:
- **Semantic vector search** — sentence-transformers embeddings stored natively in Neo4j
- **Multi-hop graph traversal** — traverse entity relationships across documents
- **Verifiable citations** — every claim traced to its source with a cosine-similarity confidence score
- **Modular architecture** — clean separation of concerns across dedicated sub-packages

---

## 📁 Project Structure

```
knowledge-intelligence-platform/
├── app/
│   ├── ingestion/
│   │   ├── entity_extractor.py     # LLM-based entity & relationship extraction
│   │   ├── chunking.py             # Text chunking utilities
│   │   └── document_processor.py  # Ingestion pipeline orchestrator
│   │
│   ├── graph/
│   │   ├── neo4j_manager.py        # Driver lifecycle (open / close / clear)
│   │   ├── graph_builder.py        # Write ops: add_entity, add_relationship, setup_index
│   │   └── graph_queries.py        # Read ops: vector_search, keyword_search, multi-hop
│   │
│   ├── embeddings/
│   │   ├── embedder.py             # SentenceTransformer wrapper (no Streamlit)
│   │   └── embedding_service.py    # st.cache_resource singleton for the app
│   │
│   ├── retrieval/
│   │   ├── vector_retriever.py     # Focused wrapper for vector index search
│   │   ├── keyword_retriever.py    # Focused wrapper for CONTAINS fallback
│   │   └── retrieval_service.py    # Orchestrates embed → search → expand → map
│   │
│   ├── generation/
│   │   ├── answer_generator.py     # LLM answer generation
│   │   └── citation_verifier.py    # [N] regex extraction → Citation dataclasses
│   │
│   ├── models/
│   │   ├── entity.py               # Entity dataclass (with optional embedding field)
│   │   ├── relationship.py         # Relationship dataclass
│   │   └── citation.py             # Citation + AnswerWithCitations dataclasses
│   │
│   ├── utils/
│   │   ├── config.py               # Immutable Config from env vars + .env
│   │   ├── logger.py               # Structured stdout logging
│   │   └── helpers.py              # make_entity_id, truncate, clamp
│   │
│   └── main.py                     # Streamlit entry point
│
├── scripts/
│   └── migrate_add_embeddings.py   # Back-fill embeddings on existing graph nodes
│
├── tests/
│   ├── test_embeddings.py          # Embedder dimension, norm, semantic similarity
│   ├── test_retrieval.py           # CitationVerifier, context builder
│   └── test_graph.py               # GraphBuilder (mocked), helper functions
│
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
│
├── .env                            # Environment variable template
├── requirements.txt
└── README.md
```

---

## 🚀 Quick Start

### 1. Prerequisites

| Service | Version | Purpose |
|---------|---------|---------|
| Neo4j | **5.11+** (5.21 recommended) | Graph + vector index |
| Ollama | any | Local LLM inference |

```bash
# Pull the LLM model
ollama pull llama3.2

# Start Neo4j via Docker
docker run -d \
  --name kip-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5.21
```

### 2. Install dependencies

```bash
cd knowledge-intelligence-platform
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env .env.local   # or edit .env directly
# Edit NEO4J_PASSWORD, OLLAMA_HOST, LLM_MODEL as needed
```

### 4. Run the app

```bash
# IMPORTANT: always run from the project root
streamlit run app/main.py
```

### 5. First-time setup (in-app)

1. **Tab 3 → "🔧 Setup Vector Index"** — creates the Neo4j vector index
2. **Tab 1** — ingest the sample documents (embeddings computed automatically)
3. **Tab 2** — ask questions and get cited answers

---

## 🐳 Docker (Full Stack)

```bash
cd docker
docker compose up
# App: http://localhost:8501
# Neo4j Browser: http://localhost:7474
```

---

## 🗄️ Migration (Existing Data)

If you have Entity nodes without embeddings (from before the vector search upgrade):

```bash
# Dry run first
python scripts/migrate_add_embeddings.py --dry-run

# Apply
python scripts/migrate_add_embeddings.py
```

---

## 🧪 Running Tests

```bash
# From the project root
pytest tests/ -v

# Individual test files
pytest tests/test_embeddings.py -v   # requires model download (~90MB)
pytest tests/test_retrieval.py -v    # no external deps
pytest tests/test_graph.py -v        # mocked Neo4j, no real DB needed
```

---

## 🏗️ Architecture

```
Ingestion:  Text → EntityExtractor → Embedder → GraphBuilder → Neo4j

Retrieval:  Query → Embedder → VectorRetriever ─┐
                                                 ├─ RetrievalService → source_map
                             KeywordRetriever ──┘   + multi-hop expansion

Generation: source_map → AnswerGenerator → raw answer
                       → CitationVerifier → List[Citation]
                       → AnswerWithCitations
```

---

## ⚙️ Configuration Reference

| Env Var | Default | Description |
|---------|---------|-------------|
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j Bolt connection string |
| `NEO4J_USER` | `neo4j` | Neo4j username |
| `NEO4J_PASSWORD` | `password` | Neo4j password |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `LLM_MODEL` | `llama3.2` | Ollama model name |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |
| `EMBEDDING_DIM` | `384` | Embedding dimensionality |
| `VECTOR_INDEX_NAME` | `entity_embedding` | Neo4j vector index name |
| `VECTOR_TOP_K` | `10` | Number of vector search results |

---

## 📝 License

MIT License
