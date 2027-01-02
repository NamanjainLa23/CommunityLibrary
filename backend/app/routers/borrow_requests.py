from typing import List
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import get_current_user
from app.db import get_db
from app.models.book import Book as BookModel
from app.models.borrow import BorrowRequest as BorrowModel
from app.schemas import borrow as schemas
from app.services import ACTIVE, OUT, display_name, notify, shares_community

router = APIRouter(prefix="/api/borrow_requests", tags=["borrow_requests"])
IST = timezone(timedelta(hours=5, minutes=30))  # Render's clock is UTC

# (current, next) -> who may make the move
TRANSITIONS = {
    ("pending", "approved"): "owner",
    ("pending", "rejected"): "owner",
    ("pending", "cancelled"): "requester",
    ("approved", "completed"): "owner",          # book handed over
    ("approved", "rejected"): "owner",
    ("approved", "cancelled"): "requester",
    ("completed", "return_requested"): "requester",
    ("completed", "returned"): "owner",          # borrower handed it back without using the app
    ("return_requested", "returned"): "owner",
    ("return_requested", "completed"): "requester",  # return withdrawn
}


def to_out(br: BorrowModel, viewer) -> dict:
    other = br.owner if viewer.id == br.requester_id else br.requester
    return {
        "id": br.id, "requester_id": br.requester_id, "owner_id": br.owner_id, "book_id": br.book_id,
        "status": br.status, "message": br.message, "created_at": br.created_at,
        "requester_username": br.requester.username, "requester_name": display_name(br.requester),
        "owner_username": br.owner.username, "owner_name": display_name(br.owner),
        "book_title": br.book.title, "book_author": br.book.author, "book_image_url": br.book.image_url,
        "contact_mobile": other.mobile if br.status in ACTIVE else None,
    }


def listing(db: Session, viewer, *filters) -> list:
    rows = (
        db.query(BorrowModel)
        .options(joinedload(BorrowModel.book), joinedload(BorrowModel.owner), joinedload(BorrowModel.requester))
        .filter(*filters)
        .order_by(BorrowModel.created_at.desc(), BorrowModel.id.desc())
        .all()
    )
    return [to_out(r, viewer) for r in rows]


def lock_book(db: Session, book_id) -> BookModel:
    """Row lock so two concurrent actions can't both reserve the same copy."""
    return db.query(BookModel).filter(BookModel.id == book_id).with_for_update().first()


@router.post("/", response_model=schemas.BorrowRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: schemas.BorrowRequestCreate, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    book = lock_book(db, payload.book_id)
    if not book or (
        book.owner_id != user.id
        and not (book.is_public and shares_community(db, user.id, book.owner_id))
    ):
        raise HTTPException(status_code=404, detail="Book not found")
    if book.owner_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot borrow your own book")

    on_book = db.query(BorrowModel).filter(BorrowModel.book_id == book.id)
    if on_book.filter(BorrowModel.requester_id == user.id, BorrowModel.status.in_(("pending",) + ACTIVE)).first():
        raise HTTPException(status_code=400, detail="You already have an open request for this book")
    if on_book.filter(BorrowModel.status.in_(ACTIVE)).first():
        raise HTTPException(status_code=409, detail="This book is currently with someone else")

    br = BorrowModel(
        requester_id=user.id, owner_id=book.owner_id, book_id=book.id,
        status="pending", message=(payload.message or "").strip() or None,
    )
    db.add(br)
    notify(db, tasks, book.owner_id, f"Borrow request: {book.title}",
           f"{display_name(user)} would like to borrow your book." + (f' "{br.message}"' if br.message else ""),
           "/activity?tab=lending")
    db.commit()
    db.refresh(br)
    return to_out(br, user)


@router.get("/me", response_model=List[schemas.BorrowRequestOut])
def my_requests(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return listing(db, user, BorrowModel.requester_id == user.id)


@router.get("/received", response_model=List[schemas.BorrowRequestOut])
def received_requests(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return listing(db, user, BorrowModel.owner_id == user.id)


@router.get("/lent", response_model=List[schemas.BorrowRequestOut])
def lent_items(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return listing(db, user, BorrowModel.owner_id == user.id, BorrowModel.status.in_(OUT + ("returned",)))


@router.patch("/{req_id}/status", response_model=schemas.BorrowRequestOut)
def update_request_status(
    req_id: int, payload: schemas.BorrowRequestUpdate, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    br = db.query(BorrowModel).filter(BorrowModel.id == req_id).first()
    if not br or user.id not in (br.owner_id, br.requester_id):
        raise HTTPException(status_code=404, detail="Borrow request not found")

    book = lock_book(db, br.book_id)
    db.refresh(br)  # re-read now that we hold the lock

    new = payload.status
    actor = TRANSITIONS.get((br.status, new))
    if not actor:
        raise HTTPException(status_code=400, detail="This request has already changed. Refresh and try again.")
    if user.id != (br.owner_id if actor == "owner" else br.requester_id):
        raise HTTPException(status_code=403, detail=f"Only the {'owner' if actor == 'owner' else 'borrower'} can do that")

    if new in ("approved", "completed") and br.status != "return_requested":
        clash = db.query(BorrowModel.id).filter(
            BorrowModel.book_id == br.book_id, BorrowModel.id != br.id, BorrowModel.status.in_(ACTIVE)
        ).first()
        if clash:
            raise HTTPException(status_code=409, detail="This book is already promised to someone else")

    old, br.status = br.status, new

    owner, borrower = display_name(br.owner), display_name(br.requester)
    to_borrower, to_owner = "/activity?tab=borrowing", "/activity?tab=lending"
    messages = {
        "approved": (br.requester_id, "Request approved", f"{owner} approved your request. Arrange the handover.", to_borrower),
        "rejected": (br.requester_id, "Request declined", f"{owner} declined your request.", to_borrower),
        "return_requested": (br.owner_id, "Return requested", f"{borrower} is ready to return your book.", to_owner),
        "returned": (br.requester_id, "Return confirmed", f"{owner} confirmed they received the book.", to_borrower),
        "cancelled": (br.owner_id, "Request cancelled", f"{borrower} cancelled their request.", to_owner),
        "completed": (br.requester_id, "Book handed over", f"{owner} marked the book as given to you.", to_borrower),
    }
    if old == "return_requested" and new == "completed":
        messages["completed"] = (br.owner_id, "Return withdrawn", f"{borrower} is keeping the book a bit longer.", to_owner)
    recipient, title, body, link = messages[new]
    # handover and return: both people get the book's details by email
    transaction = new == "returned" or (old, new) == ("approved", "completed")
    info = None
    if transaction:
        info = {"title": book.title, "author": book.author, "isbn": book.isbn, "cover": book.image_url,
                "date": datetime.now(IST).strftime("%d %b %Y")}
    notify(db, tasks, recipient, f"{title}: {book.title}", body, link, info)

    if transaction:
        receipt = (
            f"You marked the book as given to {borrower}." if new == "completed"
            else f"You confirmed you received the book back from {borrower}."
        )
        notify(db, tasks, br.owner_id, f"{title}: {book.title}", receipt, to_owner, info)

    db.commit()
    db.refresh(br)
    return to_out(br, user)
