"""
SQLAlchemy ORM models.
"""

from datetime import datetime, date
from sqlalchemy import (
    Integer, String, Float, DateTime, Date, ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base


class SIPFrequency(str, enum.Enum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


class SIPStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"


class TransactionType(str, enum.Enum):
    PURCHASE = "PURCHASE"
    SIP_EXECUTION = "SIP_EXECUTION"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    purchases: Mapped[list["Purchase"]] = relationship("Purchase", back_populates="user")
    sips: Mapped[list["SIP"]] = relationship("SIP", back_populates="user")
    ledger_entries: Mapped[list["Ledger"]] = relationship("Ledger", back_populates="user")


class Purchase(Base):
    __tablename__ = "purchases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    amount_rupees: Mapped[float] = mapped_column(Float, nullable=False)
    gold_quantity: Mapped[float] = mapped_column(Float, nullable=False)  # grams, 4 dp
    gold_price: Mapped[float] = mapped_column(Float, nullable=False)     # ₹/gram at time of purchase
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship("User", back_populates="purchases")
    ledger_entries: Mapped[list["Ledger"]] = relationship("Ledger", back_populates="purchase")


class SIP(Base):
    __tablename__ = "sips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    frequency: Mapped[SIPFrequency] = mapped_column(SAEnum(SIPFrequency), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[SIPStatus] = mapped_column(SAEnum(SIPStatus), default=SIPStatus.ACTIVE)
    next_execution: Mapped[date] = mapped_column(Date, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="sips")
    ledger_entries: Mapped[list["Ledger"]] = relationship("Ledger", back_populates="sip")


class Ledger(Base):
    __tablename__ = "ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    purchase_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("purchases.id"), nullable=True)
    sip_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("sips.id"), nullable=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    gold_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    transaction_type: Mapped[TransactionType] = mapped_column(SAEnum(TransactionType), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship("User", back_populates="ledger_entries")
    purchase: Mapped["Purchase | None"] = relationship("Purchase", back_populates="ledger_entries")
    sip: Mapped["SIP | None"] = relationship("SIP", back_populates="ledger_entries")
