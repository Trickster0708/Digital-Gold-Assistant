"""
/sip/* routers – create, pause, resume, cancel SIPs.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import SIPCreateRequest, SIPActionRequest, SIPResponse
from app.services import sip_service
from app.utils.validators import ValidationError

router = APIRouter(prefix="/sip", tags=["sip"])


def _get_user_or_404(db: Session, user_id: int) -> None:
    if not db.query(User).filter(User.id == user_id).first():
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")


def _sip_to_response(sip) -> SIPResponse:
    return SIPResponse(
        sip_id=sip.id,
        user_id=sip.user_id,
        amount=sip.amount,
        frequency=sip.frequency,
        start_date=sip.start_date,
        status=sip.status,
        next_execution=sip.next_execution,
    )


@router.post("/create", response_model=SIPResponse, status_code=201)
def create_sip(request: SIPCreateRequest, db: Session = Depends(get_db)):
    _get_user_or_404(db, request.user_id)
    try:
        sip = sip_service.create_sip(
            db=db,
            user_id=request.user_id,
            amount=request.amount,
            frequency=request.frequency,
            start_date=request.start_date,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _sip_to_response(sip)


@router.post("/pause", response_model=SIPResponse)
def pause_sip(request: SIPActionRequest, db: Session = Depends(get_db)):
    _get_user_or_404(db, request.user_id)
    try:
        sip = sip_service.pause_sip(db=db, sip_id=request.sip_id, user_id=request.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _sip_to_response(sip)


@router.post("/resume", response_model=SIPResponse)
def resume_sip(request: SIPActionRequest, db: Session = Depends(get_db)):
    _get_user_or_404(db, request.user_id)
    try:
        sip = sip_service.resume_sip(db=db, sip_id=request.sip_id, user_id=request.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _sip_to_response(sip)


@router.post("/cancel", response_model=SIPResponse)
def cancel_sip(request: SIPActionRequest, db: Session = Depends(get_db)):
    _get_user_or_404(db, request.user_id)
    try:
        sip = sip_service.cancel_sip(db=db, sip_id=request.sip_id, user_id=request.user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _sip_to_response(sip)
