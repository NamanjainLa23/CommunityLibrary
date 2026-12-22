from typing import List
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import get_current_user
from app.db import get_db
from app.models.community import Community as CommunityModel, CommunityJoinRequest, CommunityMembership
from app.models.user import User as UserModel
from app.routers.books import serialize, visible_to_others
from app.models.book import Book as BookModel
from app.schemas import community as schemas
from app.services import cancel_orphaned_requests, display_name, notify

router = APIRouter(prefix="/api/communities", tags=["communities"])


def get_community_or_404(db: Session, community_id: UUID, lock: bool = False) -> CommunityModel:
    q = db.query(CommunityModel).filter(CommunityModel.id == community_id)
    if lock:  # serialises membership changes, so the "last admin" check can't race
        q = q.with_for_update()
    c = q.first()
    if not c:
        raise HTTPException(status_code=404, detail="Community not found")
    return c


def has_admin(db: Session, community_id) -> bool:
    return db.query(CommunityMembership.user_id).filter_by(community_id=community_id, role="admin").first() is not None


def can_manage(db: Session, user, community_id) -> bool:
    """Community admins. Site admins step in only for communities that have no admin."""
    membership = db.get(CommunityMembership, (user.id, community_id))
    if membership and membership.role == "admin":
        return True
    return bool(user.is_admin) and not has_admin(db, community_id)


def require_manager(db: Session, user, community_id):
    if not can_manage(db, user, community_id):
        raise HTTPException(status_code=403, detail="Only community admins can do that")


def summaries(db: Session, user, communities: list) -> list:
    counts = dict(db.query(CommunityMembership.community_id, func.count()).group_by(CommunityMembership.community_id))
    roles = dict(db.query(CommunityMembership.community_id, CommunityMembership.role).filter(CommunityMembership.user_id == user.id))
    mine_pending = {r[0] for r in db.query(CommunityJoinRequest.community_id).filter_by(user_id=user.id, status="pending")}
    pending = dict(
        db.query(CommunityJoinRequest.community_id, func.count())
        .filter(CommunityJoinRequest.status == "pending")
        .group_by(CommunityJoinRequest.community_id)
    )
    administered = {r[0] for r in db.query(CommunityMembership.community_id).filter(CommunityMembership.role == "admin")}
    out = []
    for c in communities:
        manage = roles.get(c.id) == "admin" or (bool(user.is_admin) and c.id not in administered)
        out.append({
            "id": c.id, "name": c.name, "member_count": counts.get(c.id, 0), "role": roles.get(c.id),
            "request_pending": c.id in mine_pending, "can_manage": manage,
            "pending_count": pending.get(c.id, 0) if manage else 0,
        })
    return out


@router.post("", response_model=schemas.CommunitySummary, status_code=status.HTTP_201_CREATED)
def create_community(payload: schemas.CommunityCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    duplicate = HTTPException(status_code=400, detail="A community with this name already exists")
    if db.query(CommunityModel.id).filter(func.lower(CommunityModel.name) == payload.name.lower()).first():
        raise duplicate
    c = CommunityModel(name=payload.name)
    db.add(c)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise duplicate
    db.add(CommunityMembership(user_id=user.id, community_id=c.id, role="admin"))
    db.commit()
    return summaries(db, user, [c])[0]


@router.get("", response_model=List[schemas.CommunitySummary])
def list_communities(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return summaries(db, user, db.query(CommunityModel).order_by(func.lower(CommunityModel.name)).all())


@router.get("/me", response_model=List[schemas.CommunitySummary])
def my_communities(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return [c for c in list_communities(db, user) if c["role"]]


@router.get("/available", response_model=List[schemas.CommunitySummary])
def available_communities(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return [c for c in list_communities(db, user) if not c["role"]]


@router.get("/join-requests", response_model=List[schemas.JoinRequestOut])
def all_join_requests(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Pending requests across every community the caller manages."""
    managed = {c["id"]: c["name"] for c in list_communities(db, user) if c["can_manage"]}
    if not managed:
        return []
    return _pending(db, list(managed), managed)


def _pending(db: Session, community_ids: list, names: dict) -> list:
    rows = (
        db.query(CommunityJoinRequest, UserModel)
        .join(UserModel, UserModel.id == CommunityJoinRequest.user_id)
        .filter(CommunityJoinRequest.community_id.in_(community_ids), CommunityJoinRequest.status == "pending")
        .order_by(CommunityJoinRequest.created_at)
        .all()
    )
    return [{
        "id": r.id, "user_id": r.user_id, "community_id": r.community_id, "community_name": names.get(r.community_id),
        "status": r.status, "username": u.username, "name": display_name(u), "created_at": r.created_at,
    } for r, u in rows]


@router.get("/{community_id}", response_model=schemas.CommunityDetail)
def get_community(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    c = get_community_or_404(db, community_id)
    detail = summaries(db, user, [c])[0]
    if detail["role"] or detail["can_manage"]:
        rows = (
            db.query(CommunityMembership).options(joinedload(CommunityMembership.user))
            .filter_by(community_id=c.id).all()
        )
        detail["members"] = sorted(
            ({"id": m.user.id, "username": m.user.username, "first_name": m.user.first_name,
              "last_name": m.user.last_name, "role": m.role} for m in rows),
            key=lambda m: (m["role"] != "admin", m["username"].lower()),
        )
    return detail


def _admin_ids(db: Session, community_id) -> list:
    ids = [r[0] for r in db.query(CommunityMembership.user_id).filter_by(community_id=community_id, role="admin")]
    return ids or [r[0] for r in db.query(UserModel.id).filter(UserModel.is_admin.is_(True))]


@router.post("/{community_id}/join")
def join_community(
    community_id: UUID, tasks: BackgroundTasks, db: Session = Depends(get_db), user=Depends(get_current_user),
):
    c = get_community_or_404(db, community_id, lock=True)
    if db.get(CommunityMembership, (user.id, c.id)):
        raise HTTPException(status_code=400, detail="You are already a member")
    if db.query(CommunityJoinRequest.id).filter_by(user_id=user.id, community_id=c.id, status="pending").first():
        raise HTTPException(status_code=400, detail="Your request is already waiting for approval")
    db.add(CommunityJoinRequest(user_id=user.id, community_id=c.id, status="pending"))
    for admin_id in _admin_ids(db, c.id):
        notify(db, tasks, admin_id, f"Join request: {c.name}",
               f"{display_name(user)} wants to join.", f"/communities/{c.id}")
    db.commit()
    return {"status": "pending"}


@router.delete("/{community_id}/join")
def cancel_join(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    removed = db.query(CommunityJoinRequest).filter_by(
        user_id=user.id, community_id=community_id, status="pending"
    ).delete()
    if not removed:
        raise HTTPException(status_code=404, detail="No pending request")
    db.commit()
    return {"status": "cancelled"}


@router.get("/{community_id}/join-requests", response_model=List[schemas.JoinRequestOut])
def list_join_requests(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    c = get_community_or_404(db, community_id)
    require_manager(db, user, c.id)
    return _pending(db, [c.id], {c.id: c.name})


@router.patch("/{community_id}/join-requests/{req_id}")
def decide_join(
    community_id: UUID, req_id: int, payload: schemas.JoinRequestUpdate, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    c = get_community_or_404(db, community_id, lock=True)
    require_manager(db, user, c.id)
    req = db.query(CommunityJoinRequest).filter_by(id=req_id, community_id=c.id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Join request not found")
    if req.status != "pending":
        raise HTTPException(status_code=409, detail="This request has already been decided")
    req.status = payload.status
    if payload.status == "approved" and not db.get(CommunityMembership, (req.user_id, c.id)):
        db.add(CommunityMembership(user_id=req.user_id, community_id=c.id, role="member"))
    verb = "approved" if payload.status == "approved" else "declined"
    notify(db, tasks, req.user_id, f"Join request {verb}: {c.name}",
           f"Your request to join {c.name} was {verb}.", f"/communities/{c.id}")
    db.commit()
    return {"status": payload.status}


@router.patch("/{community_id}/members/{user_id}")
def set_role(
    community_id: UUID, user_id: UUID, payload: schemas.RoleUpdate, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    c = get_community_or_404(db, community_id, lock=True)
    require_manager(db, user, c.id)
    member = db.get(CommunityMembership, (user_id, c.id))
    if not member:
        raise HTTPException(status_code=404, detail="Not a member")
    if member.role == "admin" and payload.role == "member":
        if db.query(CommunityMembership).filter_by(community_id=c.id, role="admin").count() == 1:
            raise HTTPException(status_code=400, detail="A community needs at least one admin")
    if member.role != payload.role:
        member.role = payload.role
        if user_id != user.id:
            what = "now an admin of" if payload.role == "admin" else "no longer an admin of"
            notify(db, tasks, user_id, c.name, f"You are {what} {c.name}.", f"/communities/{c.id}")
    db.commit()
    return {"role": member.role}


@router.delete("/{community_id}/members/{user_id}")
def remove_member(
    community_id: UUID, user_id: UUID, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    c = get_community_or_404(db, community_id, lock=True)
    require_manager(db, user, c.id)
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="Use Leave community instead")
    member = db.get(CommunityMembership, (user_id, c.id))
    if not member:
        raise HTTPException(status_code=404, detail="Not a member")
    if member.role == "admin":
        raise HTTPException(status_code=400, detail="Remove their admin role first")
    db.delete(member)
    cancel_orphaned_requests(db, user_id)
    notify(db, tasks, user_id, c.name, f"You were removed from {c.name}.", "/communities")
    db.commit()
    return {"status": "removed"}


@router.get("/{community_id}/books", response_model=List[schemas.OwnerBooks])
def community_books(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    c = get_community_or_404(db, community_id)
    if not db.get(CommunityMembership, (user.id, c.id)):
        raise HTTPException(status_code=403, detail="Join this community to see its books")
    members = db.query(CommunityMembership.user_id).filter(CommunityMembership.community_id == c.id)
    books = visible_to_others(db, user).filter(BookModel.owner_id.in_(members)).order_by(BookModel.title).all()
    groups = {}
    for book, item in zip(books, serialize(db, books, user)):
        groups.setdefault(book.owner_id, {"owner": book.owner, "books": []})["books"].append(item)
    return list(groups.values())


@router.post("/{community_id}/leave")
def leave_community(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    c = get_community_or_404(db, community_id, lock=True)
    membership = db.get(CommunityMembership, (user.id, c.id))
    if not membership:
        raise HTTPException(status_code=404, detail="You are not a member")
    deleted = False
    if membership.role == "admin":
        everyone = db.query(CommunityMembership).filter_by(community_id=c.id)
        if everyone.count() == 1:
            db.query(CommunityJoinRequest).filter_by(community_id=c.id).delete()
            db.delete(c)  # cascades to the membership
            deleted = True
        elif everyone.filter_by(role="admin").count() == 1:
            raise HTTPException(status_code=400, detail="Make another member an admin before you leave")
    if not deleted:
        db.delete(membership)
    cancel_orphaned_requests(db, user.id)
    db.commit()
    return {"status": "left", "community_deleted": deleted}


@router.get("/{community_id}/preview", response_model=schemas.Preview)
def preview_shelf(community_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Any signed-in user may browse public titles. No owner details."""
    c = get_community_or_404(db, community_id)
    members = db.query(CommunityMembership.user_id).filter(CommunityMembership.community_id == c.id)
    q = db.query(BookModel).filter(BookModel.is_public.is_(True), BookModel.owner_id.in_(members))
    return {"total": q.count(), "books": q.order_by(BookModel.created_at.desc()).limit(12).all()}