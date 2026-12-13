# Enterprise AI Knowledge Platform - Operational Runbook

## Deployment Architecture

The platform runs as a constellation of containers managed via `docker-compose.yml`:
1. **FastAPI (Gateway)**: Handles all REST requests, Auth, caching logic, and interactions with Neo4j and Ollama.
2. **Streamlit (Thin Client)**: A pure presentation layer that fetches data from FastAPI.
3. **Neo4j**: Knowledge Graph persistence.
4. **Redis**: Cache layer for vector embeddings and identical query caching.
5. **Ollama**: Local LLM orchestrator.

## Quickstart

```bash
docker-compose up --build -d
```

Services exposed:
- FastAPI Swagger UI: `http://localhost:8000/docs`
- Streamlit UI: `http://localhost:8501`
- Neo4j Browser: `http://localhost:7474`
- Redis: `localhost:6379`

## Authentication Roles
By default, the following demo users exist:
- **admin** (pw: `admin123`): Can upload, delete graph, query.
- **analyst** (pw: `analyst123`): Can upload, query. Cannot delete graph.
- **viewer** (pw: `viewer123`): Can query. Cannot upload or delete.

## Monitoring
- Structured logs stream to `stdout` in JSON format.
- Look for `audit_event` logs to see RBAC actions.
- Check Redis Cache Hit Rates via standard Redis telemetry.

## Environment Configuration
Important environment variables (override in `.env`):
- `REDIS_URL`
- `JWT_SECRET_KEY`
- `ENABLE_LANGSMITH` (True/False)
- `ENABLE_AUDIT_LOGS` (True/False)
