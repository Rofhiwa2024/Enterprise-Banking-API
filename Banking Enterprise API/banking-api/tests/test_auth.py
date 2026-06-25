import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal, Base, engine
from app.main import app
from app.models import User

client = TestClient(app)


def _reset_db() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200


def test_register_user() -> None:
    _reset_db()
    username = f"test_user_{uuid.uuid4().hex[:8]}"
    payload = {
        "email": f"{username}@example.com",
        "username": username,
        "full_name": "Test User",
        "password": "StrongPass123",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == username


def test_login_user() -> None:
    _reset_db()
    username = f"login_user_{uuid.uuid4().hex[:8]}"
    register_payload = {
        "email": f"{username}@example.com",
        "username": username,
        "full_name": "Login User",
        "password": "StrongPass123",
    }
    client.post("/api/auth/register", json=register_payload)
    payload = {
        "username": username,
        "password": "StrongPass123",
    }
    response = client.post(
        "/api/auth/login",
        data=payload,
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
