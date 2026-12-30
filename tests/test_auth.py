import uuid

from fastapi.testclient import TestClient

from app.main import create_app


def _register(client: TestClient, username: str) -> dict:
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{username}@example.com",
            "username": username,
            "full_name": "Test User",
            "password": "StrongPass123",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_health_endpoint(test_context) -> None:
    client, _ = test_context
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_register_and_login_use_isolated_database(test_context) -> None:
    client, _ = test_context
    username = f"test_user_{uuid.uuid4().hex[:8]}"
    body = _register(client, username)
    assert body["username"] == username

    response = client.post(
        "/api/auth/login",
        data={"username": username, "password": "StrongPass123"},
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert "access_token" in response.json()


def test_unexpected_errors_are_sanitized() -> None:
    application = create_app(initialize_schema=False)

    @application.get("/test-unexpected-error")
    def unexpected_error() -> None:
        raise RuntimeError("SQL detail must not be returned")

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/test-unexpected-error")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "SQL detail" not in response.text
