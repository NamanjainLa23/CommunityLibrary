from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db import get_db
from app.models.borrow import BorrowRequest
from app.models.notification import Notification
from app.routers.communities import list_communities

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(db: Session = Depends(get_db), user=Depends(get_current_user)):
    rows = (
        db.query(Notification).filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(50).all()
    )
    return [{"id": n.id, "title": n.title, "body": n.body, "link": n.link,
             "is_read": n.is_read, "created_at": n.created_at} for n in rows]


@router.get("/summary")
def summary(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Badge counts."""
    mine = db.query(BorrowRequest).filter(BorrowRequest.owner_id == user.id)
    return {
        "unread": db.query(Notification).filter_by(user_id=user.id, is_read=False).count(),
        "lending": mine.filter(BorrowRequest.status.in_(("pending", "return_requested"))).count(),
        "communities": sum(c["pending_count"] for c in list_communities(db, user)),
    }


@router.post("/read-all")
def read_all(db: Session = Depends(get_db), user=Depends(get_current_user)):
    db.query(Notification).filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.post("/{notification_id}/read")
def read_one(notification_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    db.query(Notification).filter_by(id=notification_id, user_id=user.id).update({"is_read": True})
    db.commit()
    return {"ok": True}
