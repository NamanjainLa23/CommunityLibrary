from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class BorrowRequestCreate(BaseModel):
    book_id: UUID
    message: Optional[str] = Field(None, max_length=500)


class BorrowRequestOut(BaseModel):
    id: int
    requester_id: UUID
    owner_id: UUID
    book_id: UUID
    status: str
    message: Optional[str] = None
    created_at: Optional[datetime] = None
    requester_username: Optional[str] = None
    requester_name: Optional[str] = None
    owner_username: Optional[str] = None
    owner_name: Optional[str] = None
    book_title: Optional[str] = None
    book_author: Optional[str] = None
    book_image_url: Optional[str] = None
    # the other person's contact, only while a handover is in progress
    contact_mobile: Optional[str] = None


class BorrowRequestUpdate(BaseModel):
    status: str
