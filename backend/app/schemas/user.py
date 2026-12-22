import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def clean_mobile(value: str) -> str:
    return re.sub(r"[\s\-().]", "", value or "")


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.\-]+$")
    email: EmailStr
    first_name: Optional[str] = Field(None, max_length=60)
    last_name: Optional[str] = Field(None, max_length=60)
    mobile: str
    password: str = Field(min_length=8, max_length=72)

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("mobile")
    @classmethod
    def valid_mobile(cls, v):
        v = clean_mobile(v)
        if not re.fullmatch(r"\+?\d{7,15}", v):
            raise ValueError("Enter a valid mobile number (7-15 digits)")
        return v


class PublicUser(BaseModel):
    """What other members may see: no contact details."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class UserOut(PublicUser):
    """The signed-in user's own record. Plain str so legacy rows never fail to serialise."""
    email: str
    mobile: Optional[str] = None
    is_active: Optional[bool] = True
    created_at: Optional[datetime] = None
    is_admin: bool = False


class UserLogin(BaseModel):
    mobile: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str
