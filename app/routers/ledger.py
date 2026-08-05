"""
/ledger and /logs endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import Ledger, User
from app.schemas import LedgerEntryResponse

router = APIRouter(tags=["ledger"])


@router.get("/ledger/{user_id}", response_model=List[LedgerEntryResponse])
def get_ledger(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

    entries = (
        db.query(Ledger)
        .filter(Ledger.user_id == user_id)
        .order_by(Ledger.timestamp.desc())
        .all()
    )
    return [
        LedgerEntryResponse(
            id=e.id,
            user_id=e.user_id,
            purchase_id=e.purchase_id,
            sip_id=e.sip_id,
            amount=e.amount,
            gold_quantity=e.gold_quantity,
            transaction_type=e.transaction_type,
            timestamp=e.timestamp,
        )
        for e in entries
    ]


@router.get("/logs/{user_id}")
def get_logs(user_id: int, db: Session = Depends(get_db)):
    """
    Returns a summary of all purchases and SIPs for a user
    so their journey can be reconstructed.
    """
    from app.models import Purchase, SIP

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")

    purchases = db.query(Purchase).filter(Purchase.user_id == user_id).all()
    sips = db.query(SIP).filter(SIP.user_id == user_id).all()

    return {
        "user_id": user_id,
        "user_name": user.name,
        "purchases": [
            {
                "id": p.id,
                "amount_rupees": p.amount_rupees,
                "gold_quantity": p.gold_quantity,
                "gold_price": p.gold_price,
                "created_at": p.created_at.isoformat(),
            }
            for p in purchases
        ],
        "sips": [
            {
                "id": s.id,
                "amount": s.amount,
                "frequency": s.frequency.value,
                "status": s.status.value,
                "start_date": s.start_date.isoformat(),
                "next_execution": s.next_execution.isoformat(),
            }
            for s in sips
        ],
    }
