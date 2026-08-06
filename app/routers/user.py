"""
/users router – user management endpoints (create user, list users, get user).
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import UserCreateRequest, UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserResponse, status_code=201)
def create_user(request: UserCreateRequest, db: Session = Depends(get_db)):
    """
    Create a new user. 
    If `id` is provided (e.g. id=2), creates user with that specific ID.
    Otherwise, auto-generates the next sequential ID.
    """
    if request.id is not None:
        existing = db.query(User).filter(User.id == request.id).first()
        if existing:
            raise HTTPException(
                status_code=409, 
                detail=f"User with ID {request.id} already exists."
            )
        user = User(id=request.id, name=request.name)
    else:
        user = User(name=request.name)

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("", response_model=List[UserResponse])
def list_users(
    query: Optional[str] = Query(None, description="Search users by name (case-insensitive substring match)"),
    user_id: Optional[int] = Query(None, alias="id", description="Filter user by exact ID"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of users to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """
    List registered users with optional query filters (search by name, filter by ID, pagination).
    """
    q = db.query(User)
    if user_id is not None:
        q = q.filter(User.id == user_id)
    if query:
        q = q.filter(User.name.ilike(f"%{query}%"))
    return q.offset(offset).limit(limit).all()



@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    """
    Get user details by ID.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
    return user
