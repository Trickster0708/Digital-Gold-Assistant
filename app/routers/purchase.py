"""
/buy router – direct gold purchase endpoint (bypasses chat intent detection).
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import BuyRequest, PurchaseResponse
from app.services.purchase_service import execute_purchase
from app.utils.validators import ValidationError

router = APIRouter(prefix="/buy", tags=["purchase"])


@router.post("", response_model=PurchaseResponse, status_code=201)
def buy_gold(request: BuyRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {request.user_id} not found.")

    try:
        purchase, was_duplicate = execute_purchase(
            db=db,
            user_id=request.user_id,
            amount_rupees=request.amount_rupees,
            request_id=request.request_id,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if was_duplicate:
        raise HTTPException(
            status_code=200,
            detail="Already processed.",
        )

    return PurchaseResponse(
        purchase_id=purchase.id,
        user_id=purchase.user_id,
        request_id=purchase.request_id,
        amount_rupees=purchase.amount_rupees,
        gold_quantity=purchase.gold_quantity,
        gold_price=purchase.gold_price,
        created_at=purchase.created_at,
    )
