# Authentication & Security Architecture (`AUTH.md`)

## 1. Storage Mechanism & User Database

The application implements an **in-memory user store (`users_db`)** located in [app/api/middleware/auth.py](file:///c:/Users/HP/OneDrive/Desktop/AI%20Project/awesome-llm-apps/rag_tutorials/knowledge-intelligence-platform/app/api/middleware/auth.py#L14-L30). 

* **Storage Type:** Hardcoded Python Dictionary inside `users_db`.
* **Password Verification:** Currently uses straightforward equality comparison (`verify_password`) designed for rapid local demonstration and automated integration testing.

---

## 2. Default Seed Users & Development Credentials

The system automatically initializes with three role-scoped development accounts upon backend startup:

| Username | Password | Assigned Role | Permitted Routes & Capabilities |
| :--- | :--- | :--- | :--- |
| `admin` | `admin123` | **`admin`** | **Full Access:** Document Ingestion (`POST /ingestion/`), Knowledge Graph Management (`POST /graph/init`), RAG Retrieval (`POST /retrieval/query`), Analytics & Audit Logs. |
| `analyst` | `analyst123` | **`analyst`** | **Operation Access:** Document Ingestion, RAG Retrieval, Job Status Monitoring, Knowledge Graph Visualizations. |
| `viewer` | `viewer123` | **`viewer`** | **Read-Only Access:** RAG Retrieval Queries, Analytics Dashboard View, Knowledge Graph Inspection. |

---

## 3. JWT Token Generation Flow (`POST /auth/token`)

Authentication uses the **OAuth2 Password Bearer Flow** producing JSON Web Tokens (JWT) signed with HMAC-SHA256 (`HS256`).

### Endpoint
* **URL:** `POST /auth/token`
* **Content-Type:** `application/x-www-form-urlencoded`

### Request Payload Example
```http
POST /auth/token HTTP/1.1
Host: localhost:8000
Content-Type: application/x-www-form-urlencoded

username=admin&password=admin123
```

### Successful Response (`200 OK`)
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJhZG1pbiIsImV4cCI6MTc4Mjk3NjE1OH0.mXnA_rBzGBwsZ8HNj-utXnajUYsLvRBiWjsL0pRLq_M",
  "token_type": "bearer"
}
```

---

## 4. Role-Based Access Control (RBAC) Architecture

Route protection is enforced via the `require_role([...])` dependency injected directly into FastAPI route definitions:

```python
@router.post("/", response_model=IngestResponse)
async def ingest_documents(
    request: Request,
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    # Route execution permitted only if current_user role is 'admin' or 'analyst'
```

If an unauthenticated request is received, the gateway returns `401 Unauthorized`. If an authenticated user attempts to access an endpoint outside their role permissions (e.g., a `viewer` uploading documents), the gateway returns `403 Forbidden`.

---

## 5. Using Interactive Swagger UI (`/docs`)

To interactively test authenticated endpoints via FastAPI Swagger UI:

1. Open **http://localhost:8000/docs** in your browser.
2. Click the green padlock **`Authorize`** button near the top right of the page.
3. In the OAuth2 form modal:
   - **Username:** `admin`
   - **Password:** `admin123`
   - Leave *Client ID* and *Client Secret* blank.
4. Click **`Authorize`** and then **`Close`**.
5. All subsequent Try-It-Out executions (such as uploading binary PDFs in `POST /ingestion/` or asking questions in `POST /retrieval/query`) will automatically attach the `Authorization: Bearer <JWT>` header.

---

## 6. Programmatic API Usage (cURL / Python)

### cURL Example: Uploading a PDF Document
```bash
# 1. Obtain Token
TOKEN=$(curl -s -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123" | jq -r .access_token)

# 2. Upload Document with Authorization Header
curl -X POST "http://localhost:8000/ingestion/" \
  -H "Authorization: Bearer $TOKEN" \
  -F "files=@my_document.pdf"
```

### Verification & Audit Audit Trail
All authenticated actions are automatically logged by `AuditLogger.log_action` recording user identity, action executed, target resource, and structured payload details.
