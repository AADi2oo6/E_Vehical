import pytest
from app.core.errors import AppError
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    app = create_app()

    @app.get("/api/v1/_test-error")
    def trigger_app_error() -> None:
        raise AppError(code="SAMPLE_ERROR", message="Sample domain error", status_code=400)

    return TestClient(app)
