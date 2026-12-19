from fastapi.testclient import TestClient


def test_not_found_returns_structured_error(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "HTTP_404"
    assert body["error"]["request_id"] == response.headers["x-request-id"]


def test_app_error_returns_structured_error(client: TestClient) -> None:
    response = client.get("/api/v1/_test-error")
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "SAMPLE_ERROR"
    assert body["error"]["message"] == "Sample domain error"
    assert body["error"]["details"] == []
