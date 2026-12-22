from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.book import BookOut
from app.schemas.user import PublicUser


class CommunityCreate(BaseModel):
    name: str = Field(min_length=3, max_length=80)

    @field_validator("name", mode="before")
    @classmethod
    def collapse_spaces(cls, v):
        return " ".join(v.split()) if isinstance(v, str) else v


class CommunityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class CommunitySummary(CommunityOut):
    member_count: int = 0
    role: Optional[str] = None            # admin | member | None
    request_pending: bool = False
    can_manage: bool = False
    pending_count: int = 0                # only for managers


class Member(PublicUser):
    role: str


class CommunityDetail(CommunitySummary):
    members: List[Member] = []


class OwnerBooks(BaseModel):
    owner: PublicUser
    books: List[BookOut]


class JoinRequestUpdate(BaseModel):
    status: Literal["approved", "rejected"]


class RoleUpdate(BaseModel):
    role: Literal["admin", "member"]


class JoinRequestOut(BaseModel):
    id: int
    user_id: UUID
    community_id: UUID
    community_name: Optional[str] = None
    status: str
    username: Optional[str] = None
    name: Optional[str] = None
    created_at: Optional[datetime] = None

class PreviewBook(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    author: Optional[str] = None
    image_url: Optional[str] = None


class Preview(BaseModel):
    total: int
    books: List[PreviewBook]
