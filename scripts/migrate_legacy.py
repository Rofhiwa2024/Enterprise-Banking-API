from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from sqlalchemy import Float, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, engine
from app.models import Account, LedgerEntry, Transaction
from pipelines.reconcile import reconcile

CENT = Decimal("0.01")


def _money(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(
            "Legacy monetary value cannot be represented in cents"
        ) from exc
    if not amount.is_finite():
        raise ValueError("Legacy monetary value must be finite")
    return amount


def _prepare_schema(target_engine: Engine) -> None:
    inspector = inspect(target_engine)
    tables = set(inspector.get_table_names())
    if "transactions" in tables:
        columns = {column["name"] for column in inspector.get_columns("transactions")}
        if "idempotency_key" not in columns:
            with target_engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE transactions ADD COLUMN idempotency_key VARCHAR")
                )

        if target_engine.dialect.name == "postgresql":
            account_columns = {
                column["name"]: column["type"]
                for column in inspect(target_engine).get_columns("accounts")
            }
            transaction_columns = {
                column["name"]: column["type"]
                for column in inspect(target_engine).get_columns("transactions")
            }
            with target_engine.begin() as connection:
                if isinstance(account_columns.get("balance"), Float):
                    connection.execute(
                        text(
                            "ALTER TABLE accounts ALTER COLUMN balance "
                            "TYPE NUMERIC(18, 2) USING ROUND(balance::numeric, 2)"
                        )
                    )
                if isinstance(transaction_columns.get("amount"), Float):
                    connection.execute(
                        text(
                            "ALTER TABLE transactions ALTER COLUMN amount "
                            "TYPE NUMERIC(18, 2) USING ROUND(amount::numeric, 2)"
                        )
                    )

    Base.metadata.create_all(bind=target_engine)


def _ensure_idempotency_index(target_engine: Engine) -> None:
    inspector = inspect(target_engine)
    unique_columns = [
        set(constraint["column_names"])
        for constraint in inspector.get_unique_constraints("transactions")
    ]
    unique_columns.extend(
        set(index["column_names"])
        for index in inspector.get_indexes("transactions")
        if index.get("unique")
    )
    if {"sender_id", "idempotency_key"} in unique_columns:
        return
    with target_engine.begin() as connection:
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS "
                "uq_transactions_sender_idempotency "
                "ON transactions (sender_id, idempotency_key)"
            )
        )


def migrate_legacy_database(target_engine: Engine = engine) -> dict[str, int | bool]:
    """Upgrade the previous schema and backfill its transaction ledger once."""
    _prepare_schema(target_engine)
    session_factory = sessionmaker(bind=target_engine, expire_on_commit=False)

    with session_factory.begin() as session:
        transactions = session.query(Transaction).order_by(Transaction.id).all()
        for transaction in transactions:
            if not transaction.idempotency_key:
                transaction.idempotency_key = (
                    f"legacy-{transaction.transaction_reference}"
                )

        entries_before = session.query(LedgerEntry).count()
        if entries_before:
            report = reconcile(session)
            if not report["ok"]:
                raise RuntimeError(
                    "Existing ledger data is inconsistent; "
                    "no migration backfill was applied"
                )
            result = {
                "legacy_transactions_backfilled": 0,
                "opening_balances_backfilled": 0,
                "already_migrated": True,
            }
        else:
            accounts = session.query(Account).order_by(Account.id).all()
            account_movements = {account.id: Decimal("0.00") for account in accounts}
            for transaction in transactions:
                if transaction.status != "COMPLETED":
                    raise RuntimeError(
                        "A non-completed legacy transaction requires manual review"
                    )
                amount = _money(transaction.amount)
                if amount <= 0:
                    raise RuntimeError("A legacy transaction has a non-positive amount")
                if (
                    transaction.sender_account_id not in account_movements
                    or transaction.receiver_account_id not in account_movements
                ):
                    raise RuntimeError(
                        "A legacy transaction references a missing account"
                    )
                account_movements[transaction.sender_account_id] -= amount
                account_movements[transaction.receiver_account_id] += amount
                session.add_all(
                    [
                        LedgerEntry(
                            transaction_reference=transaction.transaction_reference,
                            idempotency_key=transaction.idempotency_key,
                            sender_id=transaction.sender_id,
                            account_id=transaction.sender_account_id,
                            entry_type="DEBIT",
                            amount=amount,
                            currency=transaction.currency,
                            created_at=transaction.created_at,
                        ),
                        LedgerEntry(
                            transaction_reference=transaction.transaction_reference,
                            idempotency_key=transaction.idempotency_key,
                            sender_id=transaction.sender_id,
                            account_id=transaction.receiver_account_id,
                            entry_type="CREDIT",
                            amount=amount,
                            currency=transaction.currency,
                            created_at=transaction.created_at,
                        ),
                    ]
                )

            opening_count = 0
            for account in accounts:
                opening_balance = (
                    _money(account.balance) - account_movements[account.id]
                )
                if opening_balance < 0:
                    raise RuntimeError(
                        f"Account {account.id} has a negative inferred opening balance"
                    )
                if opening_balance == 0:
                    continue
                reference = f"OPENING-MIGRATED-{account.id}"
                key = f"legacy-opening-{account.id}"
                session.add_all(
                    [
                        LedgerEntry(
                            transaction_reference=reference,
                            idempotency_key=key,
                            sender_id=account.user_id,
                            account_id=None,
                            entry_type="DEBIT",
                            amount=opening_balance,
                            currency=account.currency,
                        ),
                        LedgerEntry(
                            transaction_reference=reference,
                            idempotency_key=key,
                            sender_id=account.user_id,
                            account_id=account.id,
                            entry_type="CREDIT",
                            amount=opening_balance,
                            currency=account.currency,
                        ),
                    ]
                )
                opening_count += 1

            result = {
                "legacy_transactions_backfilled": len(transactions),
                "opening_balances_backfilled": opening_count,
                "already_migrated": False,
            }

    _ensure_idempotency_index(target_engine)
    with session_factory() as session:
        report = reconcile(session)
    if not report["ok"]:
        raise RuntimeError("Migration completed but reconciliation found discrepancies")
    return result


if __name__ == "__main__":
    print(migrate_legacy_database())
