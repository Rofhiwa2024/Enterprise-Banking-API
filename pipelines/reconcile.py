from collections import Counter, defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Account, LedgerEntry, Transaction


def reconcile(session: Session) -> dict[str, Any]:
    entries = session.query(LedgerEntry).order_by(LedgerEntry.id).all()
    transactions = session.query(Transaction).all()
    accounts = session.query(Account).all()
    discrepancies: list[dict[str, str]] = []

    debit_total = sum(
        (entry.amount for entry in entries if entry.entry_type == "DEBIT"),
        Decimal("0.00"),
    )
    credit_total = sum(
        (entry.amount for entry in entries if entry.entry_type == "CREDIT"),
        Decimal("0.00"),
    )
    totals_by_currency: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"DEBIT": Decimal("0.00"), "CREDIT": Decimal("0.00")}
    )
    for entry in entries:
        if entry.entry_type in {"DEBIT", "CREDIT"}:
            totals_by_currency[entry.currency][entry.entry_type] += entry.amount
    for currency, totals in totals_by_currency.items():
        if totals["DEBIT"] != totals["CREDIT"]:
            discrepancies.append(
                {
                    "type": "unbalanced_ledger",
                    "currency": currency,
                    "debits": str(totals["DEBIT"]),
                    "credits": str(totals["CREDIT"]),
                }
            )

    by_reference: dict[str, list[LedgerEntry]] = defaultdict(list)
    for entry in entries:
        by_reference[entry.transaction_reference].append(entry)
    for reference, legs in by_reference.items():
        if (
            len(legs) != 2
            or Counter(leg.entry_type for leg in legs)
            != Counter({"DEBIT": 1, "CREDIT": 1})
            or legs[0].amount != legs[1].amount
            or legs[0].currency != legs[1].currency
            or legs[0].sender_id != legs[1].sender_id
            or legs[0].idempotency_key != legs[1].idempotency_key
        ):
            discrepancies.append(
                {"type": "invalid_ledger_pair", "transaction_reference": reference}
            )

    transaction_refs = {
        transaction.transaction_reference for transaction in transactions
    }
    for transaction in transactions:
        if transaction.transaction_reference not in by_reference:
            discrepancies.append(
                {
                    "type": "transaction_without_ledger",
                    "transaction_reference": transaction.transaction_reference,
                }
            )
        elif any(
            leg.amount != transaction.amount or leg.currency != transaction.currency
            for leg in by_reference[transaction.transaction_reference]
        ):
            discrepancies.append(
                {
                    "type": "transaction_ledger_mismatch",
                    "transaction_reference": transaction.transaction_reference,
                }
            )
        else:
            legs = by_reference[transaction.transaction_reference]
            debit = next((leg for leg in legs if leg.entry_type == "DEBIT"), None)
            credit = next((leg for leg in legs if leg.entry_type == "CREDIT"), None)
            if (
                debit is None
                or credit is None
                or debit.account_id != transaction.sender_account_id
                or credit.account_id != transaction.receiver_account_id
                or debit.idempotency_key != transaction.idempotency_key
                or credit.idempotency_key != transaction.idempotency_key
            ):
                discrepancies.append(
                    {
                        "type": "transaction_ledger_mismatch",
                        "transaction_reference": transaction.transaction_reference,
                    }
                )

    for reference in by_reference.keys() - transaction_refs:
        if not reference.startswith("OPENING-"):
            discrepancies.append(
                {
                    "type": "ledger_without_transaction",
                    "transaction_reference": reference,
                }
            )

    duplicate_transactions = (
        session.query(Transaction.sender_id, Transaction.idempotency_key)
        .group_by(Transaction.sender_id, Transaction.idempotency_key)
        .having(func.count(Transaction.id) > 1)
        .all()
    )
    for sender_id, _key in duplicate_transactions:
        discrepancies.append(
            {
                "type": "duplicate_idempotency_key",
                "sender_id": str(sender_id),
            }
        )

    ledger_keys: dict[tuple[int, str], list[LedgerEntry]] = defaultdict(list)
    for entry in entries:
        ledger_keys[(entry.sender_id, entry.idempotency_key)].append(entry)
    for (sender_id, _key), legs in ledger_keys.items():
        if len(legs) != 2 or len({leg.transaction_reference for leg in legs}) != 1:
            discrepancies.append(
                {
                    "type": "duplicate_idempotency_key",
                    "sender_id": str(sender_id),
                }
            )

    account_totals: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for entry in entries:
        if entry.account_id is None:
            continue
        delta = entry.amount if entry.entry_type == "CREDIT" else -entry.amount
        account_totals[entry.account_id] += delta
    for account in accounts:
        ledger_balance = account_totals[account.id]
        if ledger_balance != account.balance:
            discrepancies.append(
                {
                    "type": "account_balance_mismatch",
                    "account_id": str(account.id),
                    "account_balance": str(account.balance),
                    "ledger_balance": str(ledger_balance),
                }
            )

    return {
        "ok": not discrepancies,
        "summary": {
            "accounts_checked": len(accounts),
            "transactions_checked": len(transactions),
            "ledger_entries_checked": len(entries),
            "debits": str(debit_total),
            "credits": str(credit_total),
        },
        "discrepancies": discrepancies,
    }
