# Enterprise Integration Audit Report (Frontend-to-Backend)

**Document Version:** 1.0.0  
**Audit Date:** July 2026  
**Auditor Roles:** Principal Software Architect, Senior Full Stack Engineer, Principal QA Engineer  
**Scope:** Complete architectural audit of the React 19 / TypeScript frontend (`frontend/src/`) and its integration with the FastAPI Python backend (`app/`).  
**Mode:** READ-ONLY Architectural Audit

---

## 1. Executive Summary

### Overall Integration Readiness Score: **42 / 100 (Alpha / Hybrid Connectivity)**

The **Enterprise AI Knowledge Platform** features a robust, production-grade backend architecture built with **FastAPI**, **LangGraph**, **Neo4j**, **Redis (RQ)**, and **Ollama/BGE-M3** hybrid retrieval pipelines. The backend APIs have been structured cleanly with role-based JWT authentication, rate limiting, and OpenAPI schema hardening for binary uploads.

However, the **React 19 / Vite / TanStack Router** frontend currently exists in a **hybrid connectivity state**:
1. **Live Data Streaming & Retrieval:** Core multimodal chat queries (`POST /retrieval/stream`), active background ingestion polling (`GET /ingestion/jobs`), and live Neo4j graph structure visualization (`GET /graph/nodes`, `GET /graph/edges`) are **fully connected** to live backend endpoints.
2. **Hardcoded Security & Session State:** Authentication is **100% mocked** in client memory (`useAuthStore`) with a static JWT token and user profile. Workspace selection and switching are purely ephemeral client state.
3. **Disconnected Configuration & Analytics:** System settings (`SettingsPage.tsx`) operate as UI-only mocks with zero backend persistence. Key analytical metrics (queries per day, SLA latency breakdown) return hardcoded arrays from backend routes rather than aggregating live telemetry.
4. **Contract Mismatches:** The global command palette (`⌘K`) fails to navigate to specific search items due to a JSON attribute mismatch (`url` vs. `path`) between the backend search route and frontend interface.

---

## 2. Architecture Overview

### System Topology Diagram

```mermaid
graph TD
    subgraph Frontend [React 19 SPA - Vite / TanStack Router]
        UI[AppShell / Pages & Components]
        Stores[Zustand Stores: Auth / Workspace / UI / Drawer]
        Services[API Service Layer: Chat / Ingestion / Graph / Analytics]
        HTTP[Axios Client & Native fetch SSE]
    end

    subgraph Backend [FastAPI Application Layer]
        RouterMain[FastAPI Router & CORS / Rate Limit Middleware]
        AuthRouter[POST /auth/token]
        IngestRouter[POST /ingestion/ & RQ Jobs]
        RetrieveRouter[POST /retrieval/query & /stream]
        GraphRouter[GET /graph/nodes, /edges, /stats]
        AnalyticsRouter[GET /analytics/metrics & /observability]
    end

    subgraph Storage & Compute
        Redis[(Redis Cache & RQ Broker)]
        Neo4j[(Neo4j Graph & Vector DB)]
        Ollama[Ollama LLM & Embedding Engines]
        Workers[Docling Layout & Multimodal Workers]
    end

    UI --> Stores
    UI --> Services
    Services --> HTTP
    HTTP -- "Bearer JWT + X-Workspace-ID" --> RouterMain
    RouterMain --> AuthRouter
    RouterMain --> IngestRouter
    RouterMain --> RetrieveRouter
    RouterMain --> GraphRouter
    RouterMain --> AnalyticsRouter
    IngestRouter --> Redis
    IngestRouter --> Workers
    RetrieveRouter --> Neo4j
    RetrieveRouter --> Ollama
    GraphRouter --> Neo4j
    AnalyticsRouter --> Redis
    AnalyticsRouter --> Neo4j
```

### Frontend Architectural Patterns
* **Routing:** Implemented via **TanStack Router** (`frontend/src/app/router.tsx`) with code-split lazy loading (`Suspense`) for all feature modules.
* **Server State Management:** Managed via **TanStack Query v5** (`frontend/src/lib/query-client.ts`) with a default `5-minute` stale time and dedicated polling intervals for asynchronous jobs (`2000ms` for upload pipeline, `3000ms` for observability metrics).
* **Client State Management:** Handled via **Zustand** stores (`useAuthStore`, `useWorkspaceStore`, `useUIStore`, `useDrawerStore`).
* **HTTP Transport:** Unified in `frontend/src/lib/axios.ts` (`apiClient`) with automatic injection of `Authorization: Bearer <token>` and `X-Workspace-ID` headers. Server-Sent Events (SSE) streaming uses native browser `fetch()` readers (`chat.service.ts`).

---

## 3. Screen-by-Screen Integration Mapping

| Screen / Feature | Status | Frontend UI Component | Frontend Service Method | Backend Endpoint | Integration Assessment & Trace Details |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Authentication / Login** | ❌ **Mock** | *None* (Missing Route) | `useAuthStore.ts` | `POST /auth/token` | **Disconnected.** There is no `/login` route in `router.tsx`. The frontend hardcodes a static JWT admin token (`eyJhbG...`) and user ID (`usr_8891`) in `useAuthStore.ts`. The backend `auth.py` endpoint is functional but unconsumed. |
| **Knowledge Workbench (Chat)** | 🟡 **Partially Connected** | `KnowledgeWorkbench.tsx`<br>`ThreadSidebar.tsx`<br>`SourceExplorer.tsx` | `ChatService.streamQuery()`<br>`ChatService.getThreads()`<br>`ChatService.getMessages()` | `POST /retrieval/stream`<br>`GET /workspaces/{id}/chat/threads`<br>`GET /chat/threads/{id}/messages` | **Connected for Streaming; Mocked Sessions.** Query submissions stream live tokens, citations, and execution traces from `POST /retrieval/stream`. However, thread list and message history endpoints return in-memory Python stubs (`_threads`, `_messages` in `main.py`). Clicking "New Chat" or "Delete Thread" does not invoke API mutations. Follow-up chips are hardcoded strings. |
| **Document Upload Center** | 🟡 **Partially Connected** | `UploadCenter.tsx` | `IngestionService.uploadFiles()`<br>`IngestionService.getJobs()` | `POST /ingestion/`<br>`GET /ingestion/jobs` | **Connected Uploads & Polling.** Drag-and-drop file upload transmits `multipart/form-data` to `POST /ingestion/`, triggering live RQ worker queues. Polling via `GET /ingestion/jobs` reflects real progress (0% -> 100%). However, `IngestionService.getJobs()` sets hardcoded fallback values (`18 chunks`, `8 entities`) if fields are missing. Clicking retry on failed jobs merely re-triggers a query refetch. |
| **Document Library** | 🟡 **Partially Connected** | `DocumentLibrary.tsx` | `IngestionService.getDocuments()` | `GET /ingestion/documents` | **Connected Read-Only.** Lists indexed files from `GET /ingestion/documents` (which maps to RQ manager history). Clicking rows opens `InspectorDrawer.tsx`. No deletion API endpoint or mutation is implemented. |
| **Graph Explorer** | 🟡 **Partially Connected** | `GraphExplorer.tsx` | `GraphService.getNodes()`<br>`GraphService.getEdges()` | `GET /graph/nodes`<br>`GET /graph/edges` | **Connected Canvas; Mocked Analytics Tools.** Fetches up to 50 live nodes and relationships from Neo4j via Cypher queries. Community cluster layout toggle alters coordinates purely in client memory. The Shortest Path modal is a static UI overlay with zero Cypher path computation. |
| **Analytics Dashboard** | 🟡 **Partially Connected** | `AnalyticsDashboard.tsx` | `AnalyticsService.getMetrics()`<br>`AnalyticsService.getObservability()` | `GET /analytics/metrics`<br>`GET /analytics/observability` | **Hybrid Live/Mock.** `GET /analytics/observability` queries live Neo4j connectivity, Redis ping, Ollama health, and RQ queue sizes. `GET /analytics/metrics` pulls real node/edge totals from Neo4j, but returns hardcoded JSON arrays for `queriesPerDay` and `latencyBreakdown`. |
| **Settings Configuration** | ❌ **Mock** | `SettingsPage.tsx` | *None* | *None* | **100% Disconnected.** Embedder encoder selection (`BAAI/bge-m3`) and wRRF sliders (`w_text`, `w_table`, `w_visual`) operate via local `useState`. Clicking "Save Settings" toggles a success notice for 3 seconds without transmitting API requests or persisting to `localStorage`. |
| **Global Command Palette (`⌘K`)**| ❌ **Broken** | `CommandPalette.tsx` | Direct `apiClient.get('/retrieval/search')` | `GET /retrieval/search` | **Contract Mismatch.** Searches backend successfully, but backend returns `{ results: [ { id, title, category, url } ] }`. Frontend expects `r.path`. Because `r.path` evaluates to `undefined`, fallback logic routes every search selection to `/workspace/{wsId}/chat`. |
| **Inspector Drawer** | 🟡 **Partially Connected** | `InspectorDrawer.tsx` | Direct URL navigation | `/uploads/{filename}` | **Partial Document Preview.** Links directly to static uploads served by FastAPI (`/uploads/{filename}`). The text viewer panel renders static simulated text surrounding the highlighted citation snippet. |

---

## 4. Detailed Missing & Broken Connections

### 1. Command Palette Route Attribute Mismatch
* **Location:** `frontend/src/components/layout/CommandPalette.tsx` (Lines 51-59) vs. `app/api/routers/retrieval.py` (Lines 164-215).
* **Root Cause:** Backend returns objects formatted as `{"id": "...", "title": "...", "category": "...", "url": "/workspace/ws_prod_01/library"}`. Frontend maps result items as `path: r.path || '/workspace/${wsId}/chat'`.
* **Impact:** Clicking any search result in the global search modal redirects the user to the chat workbench regardless of the item selected.

### 2. Missing `X-Workspace-ID` Header in SSE Fetch Stream
* **Location:** `frontend/src/services/chat.service.ts` (Lines 67-90).
* **Root Cause:** While `axios.ts` interceptors automatically inject `X-Workspace-ID: useWorkspaceStore.getState().activeWorkspaceId`, the SSE stream method (`ChatService.streamQuery`) bypasses Axios and uses native `fetch()`. It only constructs `Authorization: Bearer ${token}`.
* **Impact:** Multi-workspace isolation fails during live chat streaming if the backend enforces strict workspace scoping on `/retrieval/stream`.

### 3. Disconnected Settings Persistence
* **Location:** `frontend/src/features/settings/SettingsPage.tsx`.
* **Root Cause:** No backend endpoint exists to get or set active embedding factories or wRRF fusion weights (`w_text`, `w_table`, `w_visual`).
* **Impact:** User configuration changes are lost immediately upon navigating away or refreshing the browser.

### 4. Missing CRUD Operations for Threads and Documents
* **Location:** `ThreadSidebar.tsx` (Line 87) & `DocumentLibrary.tsx`.
* **Root Cause:** Clicking the delete icon (`Trash2`) on a chat session triggers `e.stopPropagation()` with no handler attached. Similarly, document rows lack deletion controls.
* **Impact:** Users cannot remove outdated chat sessions or delete ingested documents from the vector store and knowledge graph.

### 5. Shortest Path Graph Analyzer Placeholder
* **Location:** `frontend/src/features/graph/GraphExplorer.tsx` (Lines 116-124).
* **Root Cause:** The path modal renders static informative text without entity selector dropdowns or an API hook to query Cypher shortest paths (`shortestPath((a)-[*..5]-(b))`).

---

## 5. State Management & Caching Audit

### TanStack Query Configuration (`queryClient.ts`)
* **Default Settings:** `staleTime: 5 minutes`, `gcTime: 30 minutes`, `retry: 1`, `refetchOnWindowFocus: false`.
* **Evaluation:** Well-tuned for enterprise dashboards. Background job progress monitoring (`UploadCenter.tsx`) correctly overrides `staleTime` using `refetchInterval: 2000` to guarantee real-time UI updates during document ingestion.

### Zustand Client Stores
* **`useAuthStore`:** Lacks persistence (`persist` middleware from `zustand/middleware`). Reloading the browser re-initializes the store to the hardcoded dummy admin user.
* **`useWorkspaceStore`:** Initialized with static array `INITIAL_WORKSPACES`. Although `WorkspaceService.getWorkspaces()` contains logic to synthesize workspace counts from `GET /graph/stats`, `useWorkspaceStore` never triggers or stores the output of `WorkspaceService.getWorkspaces()`.

---

## 6. Axios & Network Layer Audit

* **Base URL:** Correctly derived from `ENV.API_URL` (`import.meta.env.VITE_API_URL || 'http://localhost:8000'`).
* **Interceptors:** Request interceptor correctly attaches `Authorization` and `X-Workspace-ID`. Response interceptor intercepts `401 Unauthorized` responses and invokes `useAuthStore.getState().logout()`.
* **Gaps:**
  * **No Automatic Token Refresh:** If a JWT expires, the application logs out instantly without attempting to hit a refresh endpoint.
  * **No Global Error Toasting:** API failures trigger `Promise.reject(error)`, leaving component-level `try/catch` or React Query error boundaries to handle display. If unhandled, network failures fail silently in the UI.

---

## 7. Security & Authentication Audit

1. **Unprotected Route Tree:** TanStack Router (`router.tsx`) defines all application routes (`/workspace/$workspaceId/chat`, `/library`, etc.) as direct children of `rootRoute` without an authentication guard (`beforeLoad`). A unauthenticated visitor can access all application URLs directly.
2. **Exposed Hardcoded Bearer Token:** `useAuthStore.ts` contains a hardcoded JWT string with `"sub": "admin", "role": "admin"`.
3. **Backend Middleware Enforcement:** FastAPI endpoints enforce security correctly via `require_role(["admin", "analyst", ...])` in `auth.py`. Once the frontend stops injecting the hardcoded token, unauthorized access will be blocked at the API layer.

---

## 8. Implementation Roadmap (Prioritized Remediation Plan)

### Phase 1: Critical Contract Reconciliation & Security (Estimated Effort: 2 Days)
* **1.1 Fix Global Search Mapping:** Update `CommandPalette.tsx` line 57 to read `path: r.url || r.path || '/workspace/ws_prod_01/chat'`.
* **1.2 Standardize SSE Headers:** Update `ChatService.streamQuery` in `chat.service.ts` to include `'X-Workspace-ID': useWorkspaceStore.getState().activeWorkspaceId` in `fetch()` headers.
* **1.3 Implement Authentication Route Guard:** Add a `/login` route and configure TanStack Router `beforeLoad` checks to redirect unauthenticated users to `/login`.
* **1.4 Wire Live Login Endpoint:** Connect a login form to `POST /auth/token` and store the returned access token securely using Zustand `persist`.

### Phase 2: CRUD Mutational Completeness & Settings API (Estimated Effort: 3 Days)
* **2.1 Thread & Message Persistence:** Replace the in-memory dictionary stubs in `app/api/main.py` with database persistence (e.g., SQLite/PostgreSQL or Redis hashes) and wire `POST /workspaces/{id}/chat/threads` and `DELETE /workspaces/{id}/chat/threads/{threadId}` to the frontend.
* **2.2 Document Deletion API:** Add `DELETE /ingestion/documents/{job_id}` on the backend (including vector store and Neo4j subgraph cleanup) and attach a delete button to `DocumentLibrary.tsx`.
* **2.3 Settings Configuration API:** Create backend endpoints `GET /api/config/retrieval` and `PUT /api/config/retrieval` to persist embedding models and wRRF weights (`w_text`, `w_table`, `w_visual`). Wire `SettingsPage.tsx` to use TanStack Query/Mutation.

### Phase 3: Telemetry & Advanced Graph Features (Estimated Effort: 3 Days)
* **3.1 True Analytics Time-Series:** Replace hardcoded `queriesPerDay` and `latencyBreakdown` arrays in `analytics.py` with real aggregation queries driven by `AuditLogger` records.
* **3.2 Graph Shortest Path Cypher Execution:** Create `GET /graph/path?source={id}&target={id}` in `graph.py` executing `MATCH p = shortestPath((a)-[*..5]-(b)) WHERE elementId(a)=$source AND elementId(b)=$target RETURN p`. Wire `GraphExplorer.tsx` path modal to select source/target nodes and render the resulting path.
* **3.3 Real Document Text Extraction in Inspector:** Replace static preview text in `InspectorDrawer.tsx` with live chunk text fetched from the backend chunk store.
