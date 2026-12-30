from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
)
from sqlalchemy.orm import sessionmaker

from app.models import Account, LedgerEntry, Transaction
from pipelines.reconcile import reconcile
from scripts.migrate_legacy import migrate_legacy_database


def test_legacy_database_migration_backfills_balanced_ledger(tmp_path) -> None:
    legacy_engine = create_engine(
        f"sqlite:///{tmp_path / 'legacy.db'}",
        connect_args={"check_same_thread": False},
    )
    metadata = MetaData()
    users = Table(
        "users",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("email", String, unique=True, nullable=False),
        Column("username", String, unique=True, nullable=False),
        Column("hashed_password", String, nullable=False),
        Column("full_name", String, nullable=False),
        Column("is_active", Boolean, nullable=False),
        Column("created_at", DateTime(timezone=True)),
        Column("updated_at", DateTime(timezone=True)),
    )
    accounts = Table(
        "accounts",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("account_number", String, unique=True, nullable=False),
        Column("user_id", Integer, ForeignKey("users.id"), nullable=False),
        Column("balance", Float, nullable=False),
        Column("currency", String, nullable=False),
        Column("is_active", Boolean, nullable=False),
        Column("created_at", DateTime(timezone=True)),
        Column("updated_at", DateTime(timezone=True)),
    )
    transactions = Table(
        "transactions",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("transaction_reference", String, unique=True, nullable=False),
        Column("sender_id", Integer, ForeignKey("users.id"), nullable=False),
        Column("receiver_id", Integer, ForeignKey("users.id"), nullable=False),
        Column("sender_account_id", Integer, ForeignKey("accounts.id"), nullable=False),
        Column(
            "receiver_account_id", Integer, ForeignKey("accounts.id"), nullable=False
        ),
        Column("amount", Float, nullable=False),
        Column("currency", String, nullable=False),
        Column("description", String),
        Column("status", String, nullable=False),
        Column("created_at", DateTime(timezone=True)),
    )
    metadata.create_all(legacy_engine)
    created_at = datetime.now(timezone.utc)
    with legacy_engine.begin() as connection:
        connection.execute(
            users.insert(),
            [
                {
                    "id": 1,
                    "email": "sender@example.test",
                    "username": "sender",
                    "hashed_password": "not-used",
                    "full_name": "Sender",
                    "is_active": True,
                    "created_at": created_at,
                },
                {
                    "id": 2,
                    "email": "receiver@example.test",
                    "username": "receiver",
                    "hashed_password": "not-used",
                    "full_name": "Receiver",
                    "is_active": True,
                    "created_at": created_at,
                },
            ],
        )
        connection.execute(
            accounts.insert(),
            [
                {
                    "id": 10,
                    "account_number": "ACC0000000000000010",
                    "user_id": 1,
                    "balance": 80.00,
                    "currency": "USD",
                    "is_active": True,
                    "created_at": created_at,
                },
                {
                    "id": 20,
                    "account_number": "ACC0000000000000020",
                    "user_id": 2,
                    "balance": 120.00,
                    "currency": "USD",
                    "is_active": True,
                    "created_at": created_at,
                },
            ],
        )
        connection.execute(
            transactions.insert(),
            {
                "id": 100,
                "transaction_reference": "TXNLEGACY100",
                "sender_id": 1,
                "receiver_id": 2,
                "sender_account_id": 10,
                "receiver_account_id": 20,
                "amount": 20.00,
                "currency": "USD",
                "description": "legacy test",
                "status": "COMPLETED",
                "created_at": created_at,
            },
        )

    result = migrate_legacy_database(legacy_engine)
    session_factory = sessionmaker(bind=legacy_engine)
    with session_factory() as session:
        report = reconcile(session)
        transaction = session.query(Transaction).one()
        account_balances = {
            account.id: account.balance for account in session.query(Account).all()
        }
        ledger_count = session.query(LedgerEntry).count()

    assert result["legacy_transactions_backfilled"] == 1
    assert result["opening_balances_backfilled"] == 2
    assert transaction.idempotency_key == "legacy-TXNLEGACY100"
    assert account_balances == {10: Decimal("80.00"), 20: Decimal("120.00")}
    assert ledger_count == 6
    assert report["ok"] is True
    assert migrate_legacy_database(legacy_engine)["already_migrated"] is True
    legacy_engine.dispose()
