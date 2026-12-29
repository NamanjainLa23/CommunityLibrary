import os
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.db import get_db
from app.core.email import send_email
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


RESET_MINUTES = 30
_last_sent = {}  # email -> time; resets when the server restarts


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=72)


def _reset_key(user) -> str:
    # includes the password hash, so a link dies once the password changes,
    # and it can never be used as a login token
    return f"{security.SECRET_KEY}:reset:{user.hashed_password}"


@router.post("/forgot-password")
def forgot_password(payload: ForgotPassword, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(UserModel).filter(func.lower(UserModel.email) == email).first()
    now = time.time()
    recent = [t for t in _last_sent.values() if now - t < 86400]
    if user and now - _last_sent.get(email, 0) > 300 and len(recent) < 100:
        _last_sent[email] = now
        token = jwt.encode(
            {"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(minutes=RESET_MINUTES)},
            _reset_key(user), algorithm=security.ALGORITHM,
        )
        site = os.getenv("FRONTEND_URL", "https://community-library-six.vercel.app").rstrip("/")
        tasks.add_task(
            send_email, user.email, "Reset your Community Library password",
            f"Open this link to choose a new password. It works for {RESET_MINUTES} minutes.\n\n"
            f"{site}/reset-password#token={token}\n\nIf you didn't ask for this, ignore this email.",
        )
    # same answer either way, so nobody can find out who has an account
    return {"message": "If that email is registered, we've sent a reset link."}


@router.post("/reset-password")
def reset_password(payload: ResetPassword, db: Session = Depends(get_db)):
    invalid = HTTPException(status_code=400, detail="This link is invalid or has expired. Request a new one.")
    try:
        claims = jwt.decode(payload.token, options={"verify_signature": False})
        user = db.query(UserModel).filter(UserModel.id == UUID(claims["sub"])).with_for_update().first()
        if not user:
            raise invalid
        jwt.decode(payload.token, _reset_key(user), algorithms=[security.ALGORITHM], options={"require": ["exp"]})
    except (jwt.PyJWTError, KeyError, ValueError):
        raise invalid
    user.hashed_password = security.get_password_hash(payload.password)
    db.commit()
    return {"message": "Password updated"}


@router.post("/refresh")
def refresh_login(user=Depends(security.get_current_user)):
    return {"access_token": security.create_access_token(subject=user.mobile), "token_type": "bearer"}