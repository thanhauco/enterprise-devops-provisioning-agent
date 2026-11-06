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
