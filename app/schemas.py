"""
Pydantic schemas for request/response validation.
"""

from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field, field_validator

from app.models import SIPFrequency, SIPStatus, TransactionType


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------

class MessageResponse(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class UserCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="User name")
    id: Optional[int] = Field(None, gt=0, description="Optional explicit User ID")


class UserResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    class Config:
        from_attributes = True



# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    user_id: int = Field(..., gt=0, description="Existing user ID")
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    intent: str
    reply: str
    purchase_id: Optional[int] = None
    sip_id: Optional[int] = None
    data: Optional[dict] = None


# ---------------------------------------------------------------------------
# Purchase
# ---------------------------------------------------------------------------

class BuyRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    amount_rupees: float = Field(..., description="Amount in ₹")
    request_id: str = Field(..., min_length=1, max_length=64, description="Idempotency key")

    @field_validator("amount_rupees")
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v != v:  # NaN check
            raise ValueError("Amount must be a valid number")
        return v


class PurchaseResponse(BaseModel):
    purchase_id: int
    user_id: int
    request_id: str
    amount_rupees: float
    gold_quantity: float
    gold_price: float
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# SIP
# ---------------------------------------------------------------------------

class SIPCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    amount: float = Field(..., description="Amount in ₹ per execution")
    frequency: SIPFrequency
    start_date: date


class SIPActionRequest(BaseModel):
    sip_id: int = Field(..., gt=0)
    user_id: int = Field(..., gt=0)


class SIPResponse(BaseModel):
    sip_id: int
    user_id: int
    amount: float
    frequency: SIPFrequency
    start_date: date
    status: SIPStatus
    next_execution: date

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------

class LedgerEntryResponse(BaseModel):
    id: int
    user_id: int
    purchase_id: Optional[int] = None
    sip_id: Optional[int] = None
    amount: float
    gold_quantity: float
    transaction_type: TransactionType
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    gold_price: float
    currency: str = "INR"
