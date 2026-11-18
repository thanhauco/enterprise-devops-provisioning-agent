from fastapi.testclient import TestClient
from devops_agent.api import app


def test_health_endpoint():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers.get("x-correlation-id")


def test_mutating_api_requires_authentication():
    response = TestClient(app).post("/apply", json={"config_path": "x", "plan_path": "y"})
    assert response.status_code == 503


def test_read_endpoints_require_authentication(monkeypatch):
    monkeypatch.setenv("API_BEARER_TOKEN", "x" * 48)
    client = TestClient(app)
    for endpoint, payload in [
        ("/plan", {"config_path": "config/project.example.yaml"}),
        ("/intake", {"config_path": "config/project.example.yaml", "requirements": "Create API"}),
    ]:
        response = client.post(endpoint, json=payload)
        assert response.status_code == 401


def test_read_endpoints_accept_valid_bearer_token(monkeypatch, tmp_path):
    monkeypatch.setenv("API_BEARER_TOKEN", "x" * 48)
    client = TestClient(app)
    response = client.post("/plan", headers={"Authorization": f"Bearer {'x' * 48}"},
                           json={"config_path": "config/project.example.yaml"})
    assert response.status_code == 200
    assert "plan" in response.json()
