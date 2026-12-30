import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models import Account, LedgerEntry


def _mask_account_number(account_number: str) -> str:
    return f"{'*' * max(len(account_number) - 4, 4)}{account_number[-4:]}"


def _write_rows(path: Path, rows: list[dict[str, Any]], output_format: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    if output_format == "jsonl":
        with temporary_path.open("w", encoding="utf-8") as output:
            for row in rows:
                output.write(json.dumps(row, default=str) + "\n")
    else:
        fieldnames = list(rows[0]) if rows else []
        with temporary_path.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            if fieldnames:
                writer.writeheader()
                writer.writerows(rows)
    os.replace(temporary_path, path)


def export_data(
    session: Session,
    output_dir: Path,
    output_format: str = "jsonl",
) -> list[Path]:
    if output_format not in {"jsonl", "csv"}:
        raise ValueError("output_format must be 'jsonl' or 'csv'")

    accounts_by_id = {
        account.id: account
        for account in session.query(Account).order_by(Account.id).all()
    }
    ledger_rows = []
    for entry in session.query(LedgerEntry).order_by(LedgerEntry.id).all():
        account = accounts_by_id.get(entry.account_id) if entry.account_id else None
        reference = entry.transaction_reference
        if reference.startswith("OPENING-"):
            reference = (
                f"OPENING-{_mask_account_number(reference.removeprefix('OPENING-'))}"
            )
        ledger_rows.append(
            {
                "transaction_reference": reference,
                "entry_type": entry.entry_type,
                "account_number_masked": (
                    _mask_account_number(account.account_number) if account else None
                ),
                "amount": str(entry.amount),
                "currency": entry.currency,
                "created_at": (
                    entry.created_at.isoformat() if entry.created_at else None
                ),
            }
        )

    snapshot_at = datetime.now(timezone.utc).isoformat()
    account_rows = [
        {
            "account_number_masked": _mask_account_number(account.account_number),
            "balance": str(account.balance),
            "currency": account.currency,
            "is_active": account.is_active,
            "snapshot_at": snapshot_at,
        }
        for account in accounts_by_id.values()
    ]

    suffix = "jsonl" if output_format == "jsonl" else "csv"
    ledger_path = output_dir / f"ledger.{suffix}"
    accounts_path = output_dir / f"accounts.{suffix}"
    _write_rows(ledger_path, ledger_rows, output_format)
    _write_rows(accounts_path, account_rows, output_format)
    return [ledger_path, accounts_path]
