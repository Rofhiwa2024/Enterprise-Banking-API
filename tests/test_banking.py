import uuid

import pytest
from fastapi.testclient import TestClient

from app.models import Account
from pipelines.export import export_data
from pipelines.reconcile import reconcile


def _create_user(client: TestClient, label: str) -> tuple[str, str]:
    username = f"{label}_{uuid.uuid4().hex[:8]}"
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
    login = client.post(
        "/api/auth/login",
        data={"username": username, "password": "StrongPass123"},
    )
    assert login.status_code == 200
    return username, login.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_transfer_is_idempotent_and_balanced(test_context) -> None:
    client, session_factory = test_context
    sender, sender_token = _create_user(client, "sender")
    receiver, _ = _create_user(client, "receiver")
    payload = {
        "receiver_username": receiver,
        "amount": "125.25",
        "description": "test transfer",
    }

    first = client.post(
        "/api/banking/transfer",
        json=payload,
        headers={**_auth(sender_token), "Idempotency-Key": "transfer-key-0001"},
    )
    replay = client.post(
        "/api/banking/transfer",
        json=payload,
        headers={**_auth(sender_token), "Idempotency-Key": "transfer-key-0001"},
    )

    assert first.status_code == replay.status_code == 201
    assert (
        first.json()["transaction_reference"] == replay.json()["transaction_reference"]
    )
    balance = client.get("/api/banking/balance", headers=_auth(sender_token)).json()
    assert balance["balance"] == "874.75"
    with session_factory() as session:
        report = reconcile(session)
        assert report["ok"] is True
        assert report["summary"]["ledger_entries_checked"] == 6


@pytest.mark.parametrize("amount", [0, -1, float("nan"), "NaN", "Infinity"])
def test_invalid_amounts_are_rejected(test_context, amount) -> None:
    client, _ = test_context
    _, sender_token = _create_user(client, "sender")
    receiver, _ = _create_user(client, "receiver")

    response = client.post(
        "/api/banking/transfer",
        json={"receiver_username": receiver, "amount": amount},
        headers=_auth(sender_token),
    )
    assert response.status_code == 422


def test_insufficient_funds_are_rejected(test_context) -> None:
    client, _ = test_context
    _, sender_token = _create_user(client, "sender")
    receiver, _ = _create_user(client, "receiver")

    response = client.post(
        "/api/banking/transfer",
        json={"receiver_username": receiver, "amount": "1000.01"},
        headers=_auth(sender_token),
    )
    assert response.status_code == 400


def test_transaction_history_is_limited_to_participants(test_context) -> None:
    client, _ = test_context
    receiver, _ = _create_user(client, "receiver")
    sender, sender_token = _create_user(client, "sender")
    _, outsider_token = _create_user(client, "outsider")

    transfer = client.post(
        "/api/banking/transfer",
        json={"receiver_username": receiver, "amount": "10.00"},
        headers={**_auth(sender_token), "Idempotency-Key": "ownership-key-0001"},
    )
    reference = transfer.json()["transaction_reference"]

    visible_to_sender = client.get(
        f"/api/banking/transactions/{reference}",
        headers=_auth(sender_token),
    )
    hidden_from_outsider = client.get(
        f"/api/banking/transactions/{reference}",
        headers=_auth(outsider_token),
    )
    receiver_balance = client.get(
        "/api/banking/balance",
        headers=_auth(
            client.post(
                "/api/auth/login",
                data={"username": receiver, "password": "StrongPass123"},
            ).json()["access_token"]
        ),
    )

    assert visible_to_sender.status_code == 200
    assert hidden_from_outsider.status_code == 404
    assert receiver_balance.status_code == 200
    assert receiver_balance.json()["balance"] == "1010.00"


def test_reconciliation_detects_account_balance_discrepancy(test_context) -> None:
    client, session_factory = test_context
    _, token = _create_user(client, "account_owner")
    with session_factory() as session:
        account = session.query(Account).one()
        account.balance += 1
        session.commit()
        report = reconcile(session)

    assert report["ok"] is False
    assert any(
        item["type"] == "account_balance_mismatch" for item in report["discrepancies"]
    )


def test_export_masks_account_numbers_and_omits_idempotency_keys(
    test_context, tmp_path
) -> None:
    client, session_factory = test_context
    _, sender_token = _create_user(client, "export_sender")
    receiver, _ = _create_user(client, "export_receiver")
    response = client.post(
        "/api/banking/transfer",
        json={"receiver_username": receiver, "amount": "5.00"},
        headers={**_auth(sender_token), "Idempotency-Key": "export-key-0001"},
    )
    assert response.status_code == 201

    with session_factory() as session:
        account_number = session.query(Account).first().account_number
        paths = export_data(session, tmp_path, "jsonl")

    exported = "\n".join(path.read_text(encoding="utf-8") for path in paths)
    assert account_number not in exported
    assert account_number[-4:] in exported
    assert "export-key-0001" not in exported
