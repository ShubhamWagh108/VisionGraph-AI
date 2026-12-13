import time
import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from app.api.schemas.retrieval import QueryRequest, QueryResponse, CitationSchema
from app.api.middleware.auth import require_role
from app.cache.redis_client import redis_cache
from app.observability.logger import get_structured_logger
from app.utils.config import get_config
from app.graph.neo4j_manager import Neo4jManager
from app.graph.graph_queries import GraphQueries
from app.embeddings.embedding_service import get_embedder
from app.workflows.rag_graph import build_rag_graph
from app.workflows.state import initial_state
from app.jobs.rq_manager import rq_manager
from ollama import Client as OllamaClient

log = get_structured_logger(__name__)
router = APIRouter(prefix="/retrieval", tags=["retrieval"])

@router.post("/query", response_model=QueryResponse)
async def query_knowledge_graph(
    request: Request,
    payload: QueryRequest,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    # 1. Check Cache
    cache_key = f"query_cache:{payload.query}"
    cached_res = redis_cache.get(cache_key)
    if cached_res:
        log.info("query_cache_hit", user=current_user["username"], query=payload.query)
        return QueryResponse(**cached_res)
        
    log.info("query_started", user=current_user["username"], query=payload.query)
    start_time = time.time()
    
    cfg = get_config()
    neo4j = None
    try:
        neo4j = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
    except Exception as exc:
        log.warning("query: Neo4j unavailable (%s) — using in-memory fallback", exc)
        neo4j = Neo4jManager.__new__(Neo4jManager)
        neo4j.driver = None
        neo4j.close = lambda: None

    try:
        ollama = OllamaClient(host=cfg.ollama_host)
        embedder = get_embedder()
        queries_obj = GraphQueries(neo4j)

        graph = build_rag_graph(
            queries=queries_obj,
            embedder=embedder,
            ollama_client=ollama,
            llm_model=cfg.llm_model,
        )

        final_state = graph.invoke(
            initial_state(payload.query),
            config={"recursion_limit": 25},
        )

        citations = [
            CitationSchema(**cit) for cit in final_state.get("citations", [])
        ]

        response_data = {
            "answer": final_state.get("answer", ""),
            "citations": [c.dict() for c in citations],
            "execution_trace": final_state.get("execution_trace", []),
            "latency_ms": final_state.get("latency_metrics", {}),
            "selected_tools": final_state.get("selected_tools", []),
            "query_type": final_state.get("query_type", "unknown")
        }

        redis_cache.set(cache_key, response_data, ttl=3600)

        elapsed_ms = (time.time() - start_time) * 1000
        log.info("query_completed", user=current_user["username"], latency_ms=elapsed_ms, query_type=response_data["query_type"])

        return QueryResponse(**response_data)

    except Exception as e:
        log.error("query_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if neo4j and hasattr(neo4j, 'driver') and neo4j.driver:
            neo4j.close()



@router.post("/stream")
async def stream_knowledge_graph(
    request: Request,
    payload: QueryRequest,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    async def event_generator():
        yield f"data: {json.dumps({'type': 'status', 'content': 'Executing wRRF Multimodal Search & Neo4j Traversal...'})}\n\n"
        await asyncio.sleep(0.1)
        
        cfg = get_config()
        neo4j = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
        try:
            ollama = OllamaClient(host=cfg.ollama_host)
            embedder = get_embedder()
            queries_obj = GraphQueries(neo4j)
            
            graph = build_rag_graph(
                queries=queries_obj,
                embedder=embedder,
                ollama_client=ollama,
                llm_model=cfg.llm_model,
            )
            
            final_state = graph.invoke(
                initial_state(payload.query),
                config={"recursion_limit": 25},
            )
            
            if final_state.get("error"):
                yield f"data: {json.dumps({'type': 'error', 'content': final_state['error']})}\n\n"
                return
                
            citations = final_state.get("citations", [])
            yield f"data: {json.dumps({'type': 'citations', 'citations': citations})}\n\n"
            await asyncio.sleep(0.1)
            
            trace = final_state.get("execution_trace", [])
            yield f"data: {json.dumps({'type': 'trace', 'trace': trace})}\n\n"
            await asyncio.sleep(0.1)
            
            answer = final_state.get("answer", "No answer synthesized.")
            words = answer.split()
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
                await asyncio.sleep(0.015)
                
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as e:
            log.error("stream_query_failed", error=str(e))
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        finally:
            neo4j.close()

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/search")
async def global_search(
    q: str = "",
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    if not q or not q.strip():
        return {"results": []}
    
    query_str = q.strip().lower()
    results = []
    
    # 1. Search Commands
    commands = [
        {"id": "cmd_new_chat", "title": "New Conversation", "category": "commands", "url": "/workspace/ws_prod_01/chat"},
        {"id": "cmd_upload", "title": "Upload Center", "category": "commands", "url": "/workspace/ws_prod_01/upload"},
        {"id": "cmd_library", "title": "Document Library", "category": "commands", "url": "/workspace/ws_prod_01/library"},
        {"id": "cmd_graph", "title": "Graph Explorer", "category": "commands", "url": "/workspace/ws_prod_01/graph"},
        {"id": "cmd_analytics", "title": "Analytics Dashboard", "category": "commands", "url": "/workspace/ws_prod_01/analytics"},
        {"id": "cmd_settings", "title": "Settings", "category": "commands", "url": "/workspace/ws_prod_01/settings"},
    ]
    for cmd in commands:
        if query_str in cmd["title"].lower():
            results.append(cmd)
            
    # 2. Search Settings
    settings_items = [
        {"id": "set_wrrf", "title": "wRRF Modality Weights Configuration", "category": "settings", "url": "/workspace/ws_prod_01/settings"},
        {"id": "set_models", "title": "Embedding Factory (BGE-M3 / CLIP)", "category": "settings", "url": "/workspace/ws_prod_01/settings"},
    ]
    for s in settings_items:
        if query_str in s["title"].lower():
            results.append(s)
            
    # 3. Search Documents & Jobs
    jobs = rq_manager.list_jobs(limit=50)
    for j in jobs:
        filename = j.get("filename", "")
        if query_str in filename.lower():
            results.append({
                "id": f"doc_{j['id']}",
                "title": filename,
                "subtitle": f"Modality: {j.get('modality', 'text')} • Status: {j.get('status', 'UNKNOWN')}",
                "category": "documents",
                "url": "/workspace/ws_prod_01/library"
            })
            
    # 4. Search Graph Nodes & Entities
    cfg = get_config()
    neo4j = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
    try:
        with neo4j.driver.session() as session:
            res = session.run(
                "MATCH (n) WHERE toLower(n.name) CONTAINS $q OR toLower(n.description) CONTAINS $q RETURN elementId(n) AS id, n.name AS name, labels(n)[0] AS label LIMIT 10",
                q=query_str
            )
            for r in res:
                name = r["name"] or r["label"] or "Entity"
                results.append({
                    "id": f"ent_{r['id']}",
                    "title": name,
                    "subtitle": f"Type: {r['label']}",
                    "category": "entities",
                    "url": "/workspace/ws_prod_01/graph"
                })
    except Exception as e:
        log.error("global_search_neo4j_error", error=str(e))
    finally:
        neo4j.close()
        
    return {"results": results}

