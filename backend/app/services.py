"""Rules shared by several routers: who can see what, and notifications."""
import os
from html import escape

from fastapi import BackgroundTasks, HTTPException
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


def notify(db: Session, tasks: BackgroundTasks, user_id, title: str, body: str = "", link: str = None,
           details: str = ""):
    """Queue an in-app notification (caller commits) and a best-effort email.
    `details` appears in the email only."""
    db.add(Notification(user_id=user_id, title=title, body=body, link=link))
    user = db.get(User, user_id)
    if user and user.email:
        site = os.getenv("FRONTEND_URL", "https://community-library-six.vercel.app").rstrip("/")
        url = f"{site}{link or '/notifications'}"
        parts = [body, details] if details else [body]
        text = "\n\n".join(parts) + f"\n\nOpen in Community Library: {url}"
        # these hold names and book titles typed by users, so escape them
        html = "".join("<p>" + escape(p).replace("\n", "<br>") + "</p>" for p in parts) + (
            f'<p><a href="{escape(url)}" style="display:inline-block;padding:12px 20px;'
            'background:#be185d;color:#ffffff;border-radius:8px;text-decoration:none">'
            "Open in Community Library</a></p>"
        )
        tasks.add_task(send_email, user.email, title, text, html)


def cancel_orphaned_requests(db: Session, user_id):
    """After a membership change, between people who no longer share a community:
    refuse it if a book is still out, otherwise cancel requests not yet handed over."""
    db.flush()
    peers = {row[0] for row in peer_ids(db, user_id).all()}
    open_requests = db.query(BorrowRequest).filter(
        BorrowRequest.status.in_(OPEN),
        (BorrowRequest.requester_id == user_id) | (BorrowRequest.owner_id == user_id),
    )
    stranded = [r for r in open_requests
                if (r.owner_id if r.requester_id == user_id else r.requester_id) not in peers]
    if any(r.status in OUT for r in stranded):
        # nothing is committed yet, so the membership stays
        raise HTTPException(status_code=400, detail="Return all borrowed and lent books first")
    for r in stranded:
        r.status = "cancelled"
