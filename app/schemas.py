import re
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999999999.99")


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=8, max_length=100)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_]+", value):
            raise ValueError(
                "Username must contain only letters, numbers, and underscores"
            )
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")
        if not any(char.isupper() for char in value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(char.islower() for char in value):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(char.isdigit() for char in value):
            raise ValueError("Password must contain at least one digit")
        return value


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    full_name: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


class AccountResponse(BaseModel):
    id: int
    account_number: str
    balance: Decimal
    currency: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AccountBalanceResponse(BaseModel):
    account_number: str
    balance: Decimal
    currency: str
    username: str
    full_name: str


class TransferRequest(BaseModel):
    receiver_username: str = Field(..., min_length=3, max_length=50)
    amount: Decimal = Field(..., description="Amount must be a finite positive value")
    description: Optional[str] = Field(None, max_length=200)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Decimal) -> Decimal:
        try:
            amount = value if isinstance(value, Decimal) else Decimal(str(value))
            if not amount.is_finite() or amount <= 0 or amount > MAX_AMOUNT:
                raise ValueError(
                    "Amount must be finite, positive, and within the supported range"
                )
            amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
        except (InvalidOperation, TypeError) as exc:
            raise ValueError("Amount must be a finite positive monetary value") from exc
        if amount <= 0:
            raise ValueError("Amount must be at least 0.01")
        return amount


class TransferResponse(BaseModel):
    transaction_reference: str
    sender_account: str
    receiver_account: str
    amount: Decimal
    currency: str
    description: Optional[str]
    status: str
    timestamp: datetime


class TransactionHistoryResponse(BaseModel):
    id: int
    transaction_reference: str
    sender_username: str
    receiver_username: str
    amount: Decimal
    currency: str
    description: Optional[str]
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
