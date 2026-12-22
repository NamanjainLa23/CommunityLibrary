from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean(v):
    return v.strip() if isinstance(v, str) else v


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: Optional[str] = Field(None, max_length=300)
    isbn: Optional[str] = Field(None, max_length=32)
    is_public: bool = True
    description: Optional[str] = Field(None, max_length=5000)
    image_url: Optional[str] = Field(None, max_length=1024)

    _strip = field_validator("title", "author", "isbn", "description", "image_url", mode="before")(_clean)

    @field_validator("image_url")
    @classmethod
    def http_only(cls, v):
        if v and not v.lower().startswith(("http://", "https://")):
            raise ValueError("Cover link must start with http:// or https://")
        return v or None


class BookUpdate(BookCreate):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    is_public: Optional[bool] = None


class BookFromISBN(BaseModel):
    isbn: str = Field(max_length=32)
    is_public: bool = True
    allow_duplicate: bool = False


class BookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    title: str
    author: Optional[str] = None
    isbn: Optional[str] = None
    is_public: bool
    description: Optional[str] = None
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    owner_username: Optional[str] = None
    owner_name: Optional[str] = None
    # availability
    available: bool = True
    lent_to: Optional[str] = None          # only shown to the owner
    loan_status: Optional[str] = None      # only shown to the owner
    my_request_status: Optional[str] = None
    pending_requests: int = 0              # only shown to the owner


class IsbnPreview(BaseModel):
    isbn: str
    title: str
    author: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    already_owned: bool = False


class BulkRow(BaseModel):
    row: int
    raw: str
    isbn: Optional[str] = None
    error: Optional[str] = None
