"""Rules shared by several routers: who can see what, and notifications."""
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session, aliased

from app.core.email import send_email
from app.models.borrow import BorrowRequest
from app.models.community import CommunityMembership
from app.models.notification import Notification
from app.models.user import User

# A request in one of these states reserves the book.
ACTIVE = ("approved", "completed", "return_requested")
# The book is physically with the borrower.
OUT = ("completed", "return_requested")
OPEN = ("pending",) + ACTIVE


def peer_ids(db: Session, user_id):
    """Subquery: ids of everyone sharing a community with user_id (not themself)."""
    mine, theirs = aliased(CommunityMembership), aliased(CommunityMembership)
    return (
        db.query(theirs.user_id)
        .join(mine, mine.community_id == theirs.community_id)
        .filter(mine.user_id == user_id, theirs.user_id != user_id)
        .distinct()
    )


def shares_community(db: Session, a, b) -> bool:
    mine, theirs = aliased(CommunityMembership), aliased(CommunityMembership)
    return (
        db.query(theirs.user_id)
        .join(mine, mine.community_id == theirs.community_id)
        .filter(mine.user_id == a, theirs.user_id == b)
        .first()
        is not None
    )


def display_name(user) -> str:
    full = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    return full or user.username


def notify(db: Session, tasks: BackgroundTasks, user_id, title: str, body: str = "", link: str = None):
    """Queue an in-app notification (caller commits) and a best-effort email."""
    db.add(Notification(user_id=user_id, title=title, body=body, link=link))
    user = db.get(User, user_id)
    if user and user.email:
        tasks.add_task(send_email, user.email, title, f"{body}\n\nOpen Community Library to respond.")


def cancel_orphaned_requests(db: Session, user_id):
    """After a membership change, drop pending requests between people who no longer share a community."""
    db.flush()
    peers = {row[0] for row in peer_ids(db, user_id).all()}
    pending = db.query(BorrowRequest).filter(
        BorrowRequest.status == "pending",
        (BorrowRequest.requester_id == user_id) | (BorrowRequest.owner_id == user_id),
    )
    for req in pending:
        other = req.owner_id if req.requester_id == user_id else req.requester_id
        if other not in peers:
            req.status = "cancelled"
