import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from app.models import Account, LedgerEntry, Transaction, User
from app.schemas import (
    AccountBalanceResponse,
    TransactionHistoryResponse,
    TransferRequest,
    TransferResponse,
)
from app.utils.exceptions import (
    AccountNotFoundException,
    InsufficientFundsException,
    TransferToSelfException,
    UserNotFoundException,
)

router = APIRouter(prefix="/api/banking", tags=["Banking"])


def _transfer_response(db: Session, transaction: Transaction) -> TransferResponse:
    sender_account = (
        db.query(Account).filter(Account.id == transaction.sender_account_id).first()
    )
    receiver_account = (
        db.query(Account).filter(Account.id == transaction.receiver_account_id).first()
    )
    if sender_account is None or receiver_account is None:
        raise AccountNotFoundException()
    return TransferResponse(
        transaction_reference=transaction.transaction_reference,
        sender_account=sender_account.account_number,
        receiver_account=receiver_account.account_number,
        amount=transaction.amount,
        currency=transaction.currency,
        description=transaction.description,
        status=transaction.status,
        timestamp=transaction.created_at,
    )


def _check_idempotent_replay(
    db: Session,
    transaction: Transaction,
    transfer: TransferRequest,
) -> TransferResponse:
    receiver = db.query(User).filter(User.id == transaction.receiver_id).first()
    if (
        receiver is None
        or receiver.username != transfer.receiver_username
        or transaction.amount != transfer.amount
        or transaction.description != transfer.description
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Idempotency-Key was already used for a different transfer",
        )
    return _transfer_response(db, transaction)


@router.get("/balance", response_model=AccountBalanceResponse)
def get_balance(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> AccountBalanceResponse:
    account = (
        db.query(Account)
        .filter(Account.user_id == current_user.id, Account.is_active.is_(True))
        .first()
    )
    if account is None:
        raise AccountNotFoundException()
    return AccountBalanceResponse(
        account_number=account.account_number,
        balance=account.balance,
        currency=account.currency,
        username=current_user.username,
        full_name=current_user.full_name,
    )


@router.post(
    "/transfer",
    response_model=TransferResponse,
    status_code=status.HTTP_201_CREATED,
)
def transfer_funds(
    transfer: TransferRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    idempotency_key: Annotated[
        str | None,
        Header(alias="Idempotency-Key", min_length=8, max_length=128),
    ] = None,
) -> TransferResponse:
    key = idempotency_key or secrets.token_urlsafe(24)
    existing = (
        db.query(Transaction)
        .filter(
            Transaction.sender_id == current_user.id,
            Transaction.idempotency_key == key,
        )
        .first()
    )
    if existing is not None:
        return _check_idempotent_replay(db, existing, transfer)

    sender_account = (
        db.query(Account)
        .filter(Account.user_id == current_user.id, Account.is_active.is_(True))
        .first()
    )
    if sender_account is None:
        raise AccountNotFoundException()

    if transfer.receiver_username == current_user.username:
        raise TransferToSelfException()

    receiver = (
        db.query(User)
        .filter(User.username == transfer.receiver_username, User.is_active.is_(True))
        .first()
    )
    if receiver is None:
        raise UserNotFoundException()

    receiver_account = (
        db.query(Account)
        .filter(Account.user_id == receiver.id, Account.is_active.is_(True))
        .first()
    )
    if receiver_account is None:
        raise AccountNotFoundException()
    if sender_account.currency != receiver_account.currency:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transfers require accounts with matching currencies",
        )

    try:
        debit = db.execute(
            update(Account)
            .where(
                Account.id == sender_account.id,
                Account.is_active.is_(True),
                Account.balance >= transfer.amount,
            )
            .values(balance=Account.balance - transfer.amount)
            .execution_options(synchronize_session=False)
        )
        if debit.rowcount != 1:
            raise InsufficientFundsException()

        credit = db.execute(
            update(Account)
            .where(
                Account.id == receiver_account.id,
                Account.is_active.is_(True),
            )
            .values(balance=Account.balance + transfer.amount)
            .execution_options(synchronize_session=False)
        )
        if credit.rowcount != 1:
            raise AccountNotFoundException()

        transaction_ref = f"TXN{secrets.token_hex(10).upper()}"
        transaction = Transaction(
            transaction_reference=transaction_ref,
            idempotency_key=key,
            sender_id=current_user.id,
            receiver_id=receiver.id,
            sender_account_id=sender_account.id,
            receiver_account_id=receiver_account.id,
            amount=transfer.amount,
            currency=sender_account.currency,
            description=transfer.description,
            status="COMPLETED",
        )
        db.add(
            LedgerEntry(
                transaction_reference=transaction_ref,
                idempotency_key=key,
                sender_id=current_user.id,
                account_id=sender_account.id,
                entry_type="DEBIT",
                amount=transfer.amount,
                currency=sender_account.currency,
            )
        )
        db.add(
            LedgerEntry(
                transaction_reference=transaction_ref,
                idempotency_key=key,
                sender_id=current_user.id,
                account_id=receiver_account.id,
                entry_type="CREDIT",
                amount=transfer.amount,
                currency=sender_account.currency,
            )
        )
        db.add(transaction)
        db.commit()
        db.refresh(transaction)
    except IntegrityError as exc:
        db.rollback()
        existing = (
            db.query(Transaction)
            .filter(
                Transaction.sender_id == current_user.id,
                Transaction.idempotency_key == key,
            )
            .first()
        )
        if existing is not None:
            return _check_idempotent_replay(db, existing, transfer)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transfer could not be recorded",
        ) from exc
    except Exception:
        db.rollback()
        raise

    return _transfer_response(db, transaction)


@router.get("/transactions", response_model=list[TransactionHistoryResponse])
def get_transaction_history(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[TransactionHistoryResponse]:
    transactions = (
        db.query(Transaction)
        .filter(
            (Transaction.sender_id == current_user.id)
            | (Transaction.receiver_id == current_user.id)
        )
        .order_by(Transaction.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        TransactionHistoryResponse(
            id=transaction.id,
            transaction_reference=transaction.transaction_reference,
            sender_username=transaction.sender.username,
            receiver_username=transaction.receiver.username,
            amount=transaction.amount,
            currency=transaction.currency,
            description=transaction.description,
            status=transaction.status,
            created_at=transaction.created_at,
        )
        for transaction in transactions
    ]


@router.get(
    "/transactions/{transaction_ref}",
    response_model=TransactionHistoryResponse,
)
def get_transaction_by_reference(
    transaction_ref: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> TransactionHistoryResponse:
    transaction = (
        db.query(Transaction)
        .filter(
            Transaction.transaction_reference == transaction_ref,
            (Transaction.sender_id == current_user.id)
            | (Transaction.receiver_id == current_user.id),
        )
        .first()
    )
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found or you don't have permission to view it",
        )
    return TransactionHistoryResponse(
        id=transaction.id,
        transaction_reference=transaction.transaction_reference,
        sender_username=transaction.sender.username,
        receiver_username=transaction.receiver.username,
        amount=transaction.amount,
        currency=transaction.currency,
        description=transaction.description,
        status=transaction.status,
        created_at=transaction.created_at,
    )
