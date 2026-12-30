from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from decimal import Decimal
from app.database import get_db
from app.models import Account, LedgerEntry, User
from app.schemas import UserCreate, UserResponse, Token
from app.auth import (
    authenticate_user,
    create_access_token,
    get_password_hash,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)
import secrets

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    # Check if user exists
    existing_user = (
        db.query(User)
        .filter((User.username == user_data.username) | (User.email == user_data.email))
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered",
        )

    # Create new user
    hashed_password = get_password_hash(user_data.password)
    db_user = User(
        email=user_data.email,
        username=user_data.username,
        full_name=user_data.full_name,
        hashed_password=hashed_password,
    )
    db.add(db_user)
    db.flush()
    account_number = f"ACC{secrets.token_hex(8).upper()}"
    db_account = Account(
        account_number=account_number,
        user_id=db_user.id,
        balance=Decimal("1000.00"),
    )
    db.add(db_account)
    db.flush()

    opening_reference = f"OPENING-{account_number}"
    opening_key = f"opening:{account_number}"
    db.add_all(
        [
            LedgerEntry(
                transaction_reference=opening_reference,
                idempotency_key=opening_key,
                sender_id=db_user.id,
                account_id=None,
                entry_type="DEBIT",
                amount=Decimal("1000.00"),
                currency=db_account.currency,
            ),
            LedgerEntry(
                transaction_reference=opening_reference,
                idempotency_key=opening_key,
                sender_id=db_user.id,
                account_id=db_account.id,
                entry_type="CREDIT",
                amount=Decimal("1000.00"),
                currency=db_account.currency,
            ),
        ]
    )
    db.commit()
    db.refresh(db_user)

    return db_user


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}
