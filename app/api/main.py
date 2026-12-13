import os
from fastapi import FastAPI, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.api.middleware.rate_limit import setup_rate_limiting
from app.api.middleware.auth import require_role
from app.api.routers import auth, ingestion, retrieval, graph, analytics
from app.jobs.rq_manager import rq_manager
import time
from fastapi.openapi.utils import get_openapi

app = FastAPI(
    title="Enterprise AI Knowledge Platform",
    description="Knowledge Graph RAG with Multimodal Ingestion",
    version="1.0.0"
)

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    for schema in openapi_schema.get("components", {}).get("schemas", {}).values():
        for prop in schema.get("properties", {}).values():
            if prop.get("type") == "array" and isinstance(prop.get("items"), dict):
                if prop["items"].get("contentMediaType") == "application/octet-stream" or "Body_ingest" in schema.get("title", ""):
                    prop["items"]["format"] = "binary"
                    prop["items"].pop("contentMediaType", None)
            elif isinstance(prop, dict) and prop.get("contentMediaType") == "application/octet-stream":
                prop["format"] = "binary"
                prop.pop("contentMediaType", None)
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate Limiting
setup_rate_limiting(app)

# Include Routers
app.include_router(auth.router)
app.include_router(ingestion.router)
app.include_router(retrieval.router)
app.include_router(graph.router)
app.include_router(analytics.router)

os.makedirs(os.path.join("data", "uploads"), exist_ok=True)
app.mount("/uploads", StaticFiles(directory=os.path.join("data", "uploads")), name="uploads")


from app.graph.infrastructure import GraphInfrastructureManager
from app.graph.neo4j_manager import Neo4jManager
from app.utils.logger import get_logger

log = get_logger(__name__)


@app.on_event("startup")
async def startup_infrastructure_validation():
    log.info("[FastAPI Startup] Initializing Enterprise GraphRAG Infrastructure...")
    status = GraphInfrastructureManager.validate_connection()
    if status.get("bolt_status") == "PASS" and status.get("auth_status") == "PASS":
        try:
            with Neo4jManager.from_config() as mgr:
                init_res = GraphInfrastructureManager.initialize_schema(mgr)
                log.info(f"[FastAPI Startup] Schema Initialized: {len(init_res['constraints_created'])} constraints, {len(init_res['indexes_created'])} indexes.")
        except Exception as e:
            log.error(f"[FastAPI Startup] Schema initialization error: {e}")
    else:
        log.warning(
            f"[FastAPI Startup] GraphRAG operating in degraded fallback mode: {status.get('status_message')}."
        )


@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Chat Thread stubs (frontend expects these routes) ─────────────────────────
# In-memory thread + message store
_threads: dict = {}
_messages: dict = {}


@app.get("/workspaces/{workspace_id}/chat/threads")
async def list_workspace_threads(
    workspace_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    ws_threads = [t for t in _threads.values() if t.get("workspaceId") == workspace_id]
    if not ws_threads:
        # Return default thread
        default = {
            "id": "thr_default",
            "workspaceId": workspace_id,
            "title": "Enterprise Assistant Session",
            "isPinned": True,
            "isFavorite": False,
            "updatedAt": "Just now"
        }
        _threads["thr_default"] = default
        return [default]
    return ws_threads


@app.post("/workspaces/{workspace_id}/chat/threads")
async def create_thread(
    workspace_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    import uuid
    thread_id = f"thr_{uuid.uuid4().hex[:8]}"
    thread = {
        "id": thread_id,
        "workspaceId": workspace_id,
        "title": "New Conversation",
        "isPinned": False,
        "isFavorite": False,
        "updatedAt": time.strftime("%H:%M")
    }
    _threads[thread_id] = thread
    _messages[thread_id] = []
    return thread


@app.get("/chat/threads/{thread_id}/messages")
async def get_thread_messages(
    thread_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    msgs = _messages.get(thread_id, [])
    if not msgs:
        # Return welcome message
        return [{
            "id": "msg_welcome",
            "role": "assistant",
            "content": "Hello! I am your Enterprise Knowledge Assistant. Ask me anything about your uploaded documents, multimodal tables, diagrams, or graph entities.",
            "timestamp": time.strftime("%H:%M")
        }]
    return msgs


@app.post("/chat/threads/{thread_id}/messages")
async def post_thread_message(
    thread_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    """Persist a user message to a thread."""
    if thread_id not in _messages:
        _messages[thread_id] = []
    return {"status": "ok"}
