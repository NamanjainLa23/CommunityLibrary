import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import hashlib
import hmac

import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Swagger "Authorize" → paste access_token here (no "Bearer " prefix)
bearer_scheme = HTTPBearer()

credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)

SECRET_KEY = os.getenv("JWT_SECRET", "change-me")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def session_stamp(user) -> str:
    """Changes when the password does, which ends older logins."""
    return hmac.new(SECRET_KEY.encode(), user.hashed_password.encode(), hashlib.sha256).hexdigest()[:16]

def create_access_token(user, expires_delta: Optional[timedelta] = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode = {"sub": user.mobile, "pv": session_stamp(user), "exp": expire}
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        mobile: str | None = payload.get("sub")
        if mobile is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    from app.models.user import User as UserModel

    user = db.query(UserModel).filter(UserModel.mobile == mobile).first()
    if user is None or user.is_active is False or payload.get("pv") != session_stamp(user):
        raise credentials_exception
    return user
