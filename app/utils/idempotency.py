"""
Idempotency helpers.

A purchase request_id is stored in the purchases table (unique constraint).
This module provides a helper to check whether a given request_id was
already processed, so the router/service can short-circuit early.
"""

from sqlalchemy.orm import Session

from app.models import Purchase


def is_duplicate_request(db: Session, request_id: str) -> Purchase | None:
    """
    Return the existing Purchase if request_id was already processed,
    otherwise return None.
    """
    return db.query(Purchase).filter(Purchase.request_id == request_id).first()
