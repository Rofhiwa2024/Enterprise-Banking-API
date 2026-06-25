from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_balance_requires_auth() -> None:
    response = client.get("/api/banking/balance")
    assert response.status_code == 401


def test_transfer_requires_auth() -> None:
    payload = {"receiver_username": "someone", "amount": 10.0, "description": "test"}
    response = client.post("/api/banking/transfer", json=payload)
    assert response.status_code == 401
