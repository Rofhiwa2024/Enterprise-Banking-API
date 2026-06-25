from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import secrets
from app.database import get_db
from app.models import User, Account, Transaction
from app.schemas import (
    AccountBalanceResponse, 
    TransferRequest, 
    TransferResponse,
    TransactionHistoryResponse
)
from app.auth import get_current_active_user
from app.utils.exceptions import (
    InsufficientFundsException,
    UserNotFoundException,
    AccountNotFoundException,
    TransferToSelfException
)

router = APIRouter(prefix="/api/banking", tags=["Banking"])

@router.get("/balance", response_model=AccountBalanceResponse)
def get_balance(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get current user's account balance"""
    account = db.query(Account).filter(
        Account.user_id == current_user.id,
        Account.is_active == True
    ).first()
    
    if not account:
        raise AccountNotFoundException()
    
    return AccountBalanceResponse(
        account_number=account.account_number,
        balance=account.balance,
        currency=account.currency,
        username=current_user.username,
        full_name=current_user.full_name
    )

@router.post("/transfer", response_model=TransferResponse, status_code=status.HTTP_201_CREATED)
def transfer_funds(
    transfer: TransferRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Transfer funds to another user"""
    # Get sender's account
    sender_account = db.query(Account).filter(
        Account.user_id == current_user.id,
        Account.is_active == True
    ).first()
    
    if not sender_account:
        raise AccountNotFoundException()
    
    # Check if transferring to self
    if transfer.receiver_username == current_user.username:
        raise TransferToSelfException()
    
    # Get receiver
    receiver = db.query(User).filter(
        User.username == transfer.receiver_username,
        User.is_active == True
    ).first()
    
    if not receiver:
        raise UserNotFoundException()
    
    # Get receiver's account
    receiver_account = db.query(Account).filter(
        Account.user_id == receiver.id,
        Account.is_active == True
    ).first()
    
    if not receiver_account:
        raise AccountNotFoundException()
    
    # Check sufficient funds
    if sender_account.balance < transfer.amount:
        raise InsufficientFundsException()
    
    # Generate transaction reference
    transaction_ref = f"TXN{secrets.token_hex(10).upper()}"
    
    # Create transaction record
    transaction = Transaction(
        transaction_reference=transaction_ref,
        sender_id=current_user.id,
        receiver_id=receiver.id,
        sender_account_id=sender_account.id,
        receiver_account_id=receiver_account.id,
        amount=transfer.amount,
        description=transfer.description,
        status="COMPLETED"
    )
    
    # Update balances
    sender_account.balance -= transfer.amount
    receiver_account.balance += transfer.amount
    
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    
    return TransferResponse(
        transaction_reference=transaction.transaction_reference,
        sender_account=sender_account.account_number,
        receiver_account=receiver_account.account_number,
        amount=transaction.amount,
        currency=transaction.currency,
        description=transaction.description,
        status=transaction.status,
        timestamp=transaction.created_at
    )

@router.get("/transactions", response_model=List[TransactionHistoryResponse])
def get_transaction_history(
    limit: int = 50,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get transaction history for current user"""
    transactions = db.query(Transaction).filter(
        (Transaction.sender_id == current_user.id) | 
        (Transaction.receiver_id == current_user.id)
    ).order_by(Transaction.created_at.desc()).limit(limit).all()
    
    result = []
    for tx in transactions:
        sender = db.query(User).filter(User.id == tx.sender_id).first()
        receiver = db.query(User).filter(User.id == tx.receiver_id).first()
        
        result.append(TransactionHistoryResponse(
            id=tx.id,
            transaction_reference=tx.transaction_reference,
            sender_username=sender.username if sender else "Unknown",
            receiver_username=receiver.username if receiver else "Unknown",
            amount=tx.amount,
            currency=tx.currency,
            description=tx.description,
            status=tx.status,
            created_at=tx.created_at
        ))
    
    return result

@router.get("/transactions/{transaction_ref}", response_model=TransactionHistoryResponse)
def get_transaction_by_reference(
    transaction_ref: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get specific transaction by reference"""
    transaction = db.query(Transaction).filter(
        Transaction.transaction_reference == transaction_ref,
        (Transaction.sender_id == current_user.id) | 
        (Transaction.receiver_id == current_user.id)
    ).first()
    
    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found or you don't have permission to view it"
        )
    
    sender = db.query(User).filter(User.id == transaction.sender_id).first()
    receiver = db.query(User).filter(User.id == transaction.receiver_id).first()
    
    return TransactionHistoryResponse(
        id=transaction.id,
        transaction_reference=transaction.transaction_reference,
        sender_username=sender.username if sender else "Unknown",
        receiver_username=receiver.username if receiver else "Unknown",
        amount=transaction.amount,
        currency=transaction.currency,
        description=transaction.description,
        status=transaction.status,
        created_at=transaction.created_at
    )