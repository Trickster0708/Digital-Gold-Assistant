"""
Purchase service – core business logic for buying gold.

Rules:
- Amount is validated before any DB write
- Gold quantity = amount / price, rounded to 4 decimal places
- Amount stored rounded to 2 decimal places
- Idempotency is enforced via unique request_id
"""

import uuid
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.orm import Session

from app.models import Purchase, Ledger, TransactionType
from app.services.gold_price_service import get_current_price
from app.utils.idempotency import is_duplicate_request
from app.utils.validators import validate_purchase_amount, ValidationError
from app.services.logger import log_info, log_error


def _round_amount(value: float) -> float:
    """Round to 2 decimal places using ROUND_HALF_UP (banker's safe)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _round_gold(value: float) -> float:
    """Round to 4 decimal places using ROUND_HALF_UP."""
    return float(Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def execute_purchase(
    db: Session,
    user_id: int,
    amount_rupees: float,
    request_id: str | None = None,
) -> tuple[Purchase, bool]:
    """
    Create a gold purchase and the corresponding ledger entry.

    Returns:
        (purchase, was_duplicate)
        If was_duplicate is True, the returned purchase is the original one.

    Raises:
        ValidationError: if the amount is invalid
    """
    if request_id is None:
        request_id = str(uuid.uuid4())

    # Idempotency check
    existing = is_duplicate_request(db, request_id)
    if existing:
        log_info("duplicate_purchase_blocked", request_id=request_id, user_id=user_id)
        return existing, True

    # Validate
    validate_purchase_amount(amount_rupees)

    price = get_current_price()
    amount_rounded = _round_amount(amount_rupees)
    gold_qty = _round_gold(amount_rounded / price)

    try:
        purchase = Purchase(
            user_id=user_id,
            request_id=request_id,
            amount_rupees=amount_rounded,
            gold_quantity=gold_qty,
            gold_price=price,
        )
        db.add(purchase)
        db.flush()  # get purchase.id without committing

        ledger = Ledger(
            user_id=user_id,
            purchase_id=purchase.id,
            sip_id=None,
            amount=amount_rounded,
            gold_quantity=gold_qty,
            transaction_type=TransactionType.PURCHASE,
        )
        db.add(ledger)
        db.commit()
        db.refresh(purchase)

        log_info(
            "purchase_success",
            purchase_id=purchase.id,
            user_id=user_id,
            amount=amount_rounded,
            gold_qty=gold_qty,
            price=price,
        )
        return purchase, False

    except Exception as exc:
        db.rollback()
        log_error("purchase_db_error", error=str(exc), user_id=user_id)
        raise
