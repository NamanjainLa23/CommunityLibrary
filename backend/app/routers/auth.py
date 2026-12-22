from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.db import get_db
from app.models.user import User as UserModel
from app.schemas import user as user_schemas

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=user_schemas.UserOut)
def signup(payload: user_schemas.UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    checks = (
        (func.lower(UserModel.username) == payload.username.lower(), "Username already taken"),
        (func.lower(UserModel.email) == email, "Email already registered"),
        (UserModel.mobile == payload.mobile, "Mobile number already registered"),
    )
    for condition, message in checks:
        if db.query(UserModel.id).filter(condition).first():
            raise HTTPException(status_code=400, detail=message)

    user = UserModel(
        username=payload.username,
        email=email,
        hashed_password=security.get_password_hash(payload.password),
        first_name=(payload.first_name or "").strip() or None,
        last_name=(payload.last_name or "").strip() or None,
        mobile=payload.mobile,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="An account with these details already exists")
    db.refresh(user)
    return user


@router.post("/login", response_model=user_schemas.Token)
def login(payload: user_schemas.UserLogin, db: Session = Depends(get_db)):
    candidates = [payload.mobile, user_schemas.clean_mobile(payload.mobile)]
    user = db.query(UserModel).filter(UserModel.mobile.in_([c for c in candidates if c])).first()
    if not user or not security.verify_password(payload.password[:72], user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong mobile number or password")
    if user.is_active is False:
        raise HTTPException(status_code=403, detail="This account is disabled")
    token = security.create_access_token(subject=user.mobile)
    return {"access_token": token, "token_type": "bearer"}
