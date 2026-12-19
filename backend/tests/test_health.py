from fastapi.testclient import TestClient


def test_root_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "VoltRoute AI API"
    assert "api" in body["checks"]
    assert "database" in body["checks"]
    assert "redis" in body["checks"]
    assert "x-request-id" in response.headers


def test_api_v1_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "0.1.0"
    assert body["checks"]["api"]["status"] == "ok"
