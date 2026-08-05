"""
SIP (Systematic Investment Plan) service.

Handles creation, pause, resume, and cancel operations.
next_execution date calculation handles edge cases:
  - Monthly SIP on the 31st → clamped to last day of the next month
  - Start date in the past → next_execution is today or the first valid future date
"""

import calendar
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models import SIP, SIPStatus, SIPFrequency
from app.utils.validators import validate_purchase_amount, ValidationError
from app.services.logger import log_info, log_error


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------

def _clamp_day(year: int, month: int, day: int) -> date:
    """Return a valid date, clamping `day` to the last day of the month."""
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, max_day))


def _next_monthly(from_date: date, anchor_day: int) -> date:
    """Compute the next monthly execution date from `from_date`."""
    # Try same month first
    candidate = _clamp_day(from_date.year, from_date.month, anchor_day)
    if candidate > from_date:
        return candidate
    # Move to next month
    month = from_date.month + 1
    year = from_date.year
    if month > 12:
        month = 1
        year += 1
    return _clamp_day(year, month, anchor_day)


def _compute_next_execution(frequency: SIPFrequency, start_date: date) -> date:
    """
    Compute the first execution date.
    If start_date is in the past, advance until we reach today or later.
    """
    today = date.today()
    nxt = start_date

    while nxt < today:
        if frequency == SIPFrequency.DAILY:
            nxt += timedelta(days=1)
        elif frequency == SIPFrequency.WEEKLY:
            nxt += timedelta(weeks=1)
        elif frequency == SIPFrequency.MONTHLY:
            nxt = _next_monthly(nxt, start_date.day)

    return nxt


def compute_next_execution_after(frequency: SIPFrequency, current: date, anchor_day: int) -> date:
    """Advance `current` by one period."""
    if frequency == SIPFrequency.DAILY:
        return current + timedelta(days=1)
    elif frequency == SIPFrequency.WEEKLY:
        return current + timedelta(weeks=1)
    elif frequency == SIPFrequency.MONTHLY:
        return _next_monthly(current, anchor_day)
    raise ValueError(f"Unknown frequency: {frequency}")


# ---------------------------------------------------------------------------
# CRUD operations
# ---------------------------------------------------------------------------

def create_sip(
    db: Session,
    user_id: int,
    amount: float,
    frequency: SIPFrequency,
    start_date: date,
) -> SIP:
    """Create a new active SIP. Raises ValidationError for bad amounts."""
    validate_purchase_amount(amount)

    # Prevent duplicate active SIP (same user + frequency + amount)
    existing = (
        db.query(SIP)
        .filter(
            SIP.user_id == user_id,
            SIP.frequency == frequency,
            SIP.amount == amount,
            SIP.status == SIPStatus.ACTIVE,
        )
        .first()
    )
    if existing:
        raise ValueError(
            f"An active {frequency.value} SIP for ₹{amount:.2f} already exists (id={existing.id})."
        )

    next_exec = _compute_next_execution(frequency, start_date)

    sip = SIP(
        user_id=user_id,
        amount=amount,
        frequency=frequency,
        start_date=start_date,
        status=SIPStatus.ACTIVE,
        next_execution=next_exec,
    )
    db.add(sip)
    db.commit()
    db.refresh(sip)

    log_info("sip_created", sip_id=sip.id, user_id=user_id, frequency=frequency.value, amount=amount)
    return sip


def _get_sip_for_user(db: Session, sip_id: int, user_id: int) -> SIP:
    sip = db.query(SIP).filter(SIP.id == sip_id, SIP.user_id == user_id).first()
    if not sip:
        raise ValueError(f"SIP {sip_id} not found for user {user_id}.")
    return sip


def pause_sip(db: Session, sip_id: int, user_id: int) -> SIP:
    sip = _get_sip_for_user(db, sip_id, user_id)
    if sip.status == SIPStatus.PAUSED:
        raise ValueError("SIP is already paused.")
    if sip.status == SIPStatus.CANCELLED:
        raise ValueError("Cannot pause a cancelled SIP.")
    sip.status = SIPStatus.PAUSED
    db.commit()
    db.refresh(sip)
    log_info("sip_paused", sip_id=sip_id, user_id=user_id)
    return sip


def resume_sip(db: Session, sip_id: int, user_id: int) -> SIP:
    sip = _get_sip_for_user(db, sip_id, user_id)
    if sip.status == SIPStatus.ACTIVE:
        raise ValueError("SIP is already active.")
    if sip.status == SIPStatus.CANCELLED:
        raise ValueError("Cannot resume a cancelled SIP.")
    sip.status = SIPStatus.ACTIVE
    db.commit()
    db.refresh(sip)
    log_info("sip_resumed", sip_id=sip_id, user_id=user_id)
    return sip


def cancel_sip(db: Session, sip_id: int, user_id: int) -> SIP:
    sip = _get_sip_for_user(db, sip_id, user_id)
    if sip.status == SIPStatus.CANCELLED:
        raise ValueError("SIP is already cancelled.")
    sip.status = SIPStatus.CANCELLED
    db.commit()
    db.refresh(sip)
    log_info("sip_cancelled", sip_id=sip_id, user_id=user_id)
    return sip
