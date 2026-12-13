from fastapi.testclient import TestClient
from app.api.main import app
from app.utils.config import get_config
from unittest.mock import patch

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_login_success():
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_login_failure():
    response = client.post(
        "/auth/token",
        data={"username": "admin", "password": "wrongpassword"}
    )
    assert response.status_code == 401

def test_auth_required_endpoints():
    response = client.get("/graph/stats")
    assert response.status_code == 401 # Unauthorized because no token

def test_rbac_viewer_cannot_clear_graph():
    # Login as viewer
    token_resp = client.post("/auth/token", data={"username": "viewer", "password": "viewer123"})
    token = token_resp.json()["access_token"]
    
    # Try to clear graph
    response = client.delete(
        "/graph/clear",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403 # Forbidden (viewer cannot delete)
