from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db import get_db
from app.models.user import User as UserModel
from app.schemas.user import PublicUser, UserOut
from app.services import peer_ids

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=List[PublicUser])
def list_users(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """People who share at least one community with you."""
    return db.query(UserModel).filter(UserModel.id.in_(peer_ids(db, user.id))).order_by(UserModel.username).all()


@router.get("/me", response_model=UserOut)
def get_me(user=Depends(get_current_user)):
    return user
