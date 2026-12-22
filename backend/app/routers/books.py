import csv
import io
import zipfile
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile, status
from openpyxl import Workbook, load_workbook
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core import isbn as isbn_lib
from app.core.security import get_current_user
from app.db import get_db
from app.models.book import Book as BookModel
from app.models.borrow import BorrowRequest
from app.models.community import CommunityMembership
from app.models.user import User as UserModel
from app.schemas import book as schemas
from app.services import ACTIVE, OPEN, OUT, display_name, notify, peer_ids, shares_community

router = APIRouter(prefix="/api/books", tags=["books"])

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_BULK_ROWS = 500


def serialize(db: Session, books: list, viewer) -> list:
    """Attach owner and availability fields in one query (no per-book lookups)."""
    if not books:
        return []
    requests = (
        db.query(BorrowRequest)
        .options(joinedload(BorrowRequest.requester))
        .filter(BorrowRequest.book_id.in_([b.id for b in books]), BorrowRequest.status.in_(OPEN))
        .all()
    )
    by_book = {}
    for r in requests:
        by_book.setdefault(r.book_id, []).append(r)

    out = []
    for book in books:
        item = schemas.BookOut.model_validate(book)
        item.owner_username = book.owner.username
        item.owner_name = display_name(book.owner)
        rows = by_book.get(book.id, [])
        active = next((r for r in rows if r.status in ACTIVE), None)
        item.available = active is None
        if book.owner_id == viewer.id:
            item.pending_requests = sum(r.status == "pending" for r in rows)
            if active:
                item.loan_status = active.status
                item.lent_to = display_name(active.requester)
        else:
            mine = next((r for r in rows if r.requester_id == viewer.id), None)
            item.my_request_status = mine.status if mine else None
        out.append(item)
    return out


def visible_to_others(db: Session, viewer):
    """Public books belonging to people who share a community with the viewer."""
    return (
        db.query(BookModel)
        .options(joinedload(BookModel.owner))
        .join(UserModel, BookModel.owner_id == UserModel.id)
        .filter(BookModel.is_public.is_(True), BookModel.owner_id.in_(peer_ids(db, viewer.id)))
    )


def own_copy(db: Session, user, isbn: str):
    return db.query(BookModel).filter(
        BookModel.owner_id == user.id, BookModel.isbn.in_(isbn_lib.isbn_variants(isbn))
    ).first()


def require_isbn(raw: str) -> str:
    if not isbn_lib.is_valid_isbn(raw):
        raise HTTPException(status_code=400, detail="That is not a valid ISBN-10 or ISBN-13")
    return isbn_lib.to_isbn13(raw)


def metadata_for(db: Session, user, isbn: str) -> dict:
    # Reuse what we already know, but never copy from someone else's private book.
    known = (
        db.query(BookModel)
        .filter(
            BookModel.isbn.in_(isbn_lib.isbn_variants(isbn)),
            or_(BookModel.owner_id == user.id, BookModel.is_public.is_(True)),
        )
        .first()
    )
    if known:
        return {"title": known.title, "author": known.author,
                "description": known.description, "image_url": known.image_url}
    try:
        meta = isbn_lib.fetch_book_by_isbn(isbn)
    except isbn_lib.LookupUnavailable:
        raise HTTPException(status_code=503, detail="Book lookup is unavailable right now. Try again shortly or add it manually.")
    if not meta:
        raise HTTPException(status_code=404, detail="No book found for this ISBN. You can add it manually.")
    return meta


def get_own_book(db: Session, book_id: UUID, user) -> BookModel:
    book = db.query(BookModel).filter(BookModel.id == book_id).with_for_update().first()
    # a stranger's private book must look exactly like a missing one
    if not book or (book.owner_id != user.id and not book.is_public):
        raise HTTPException(status_code=404, detail="Book not found")
    if book.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only the owner can do that")
    return book


@router.post("/", response_model=schemas.BookOut, status_code=status.HTTP_201_CREATED)
def create_book(payload: schemas.BookCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    isbn = ""
    if payload.isbn:
        isbn = require_isbn(payload.isbn)
    book = BookModel(
        owner_id=user.id, title=payload.title, author=payload.author or "Unknown author", isbn=isbn,
        is_public=payload.is_public, description=payload.description or None, image_url=payload.image_url,
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    return serialize(db, [book], user)[0]


@router.get("/lookup", response_model=schemas.IsbnPreview)
def lookup(isbn: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    code = require_isbn(isbn)
    meta = metadata_for(db, user, code)
    return {**meta, "isbn": code, "already_owned": own_copy(db, user, code) is not None}


@router.post("/by-isbn", response_model=schemas.BookOut, status_code=status.HTTP_201_CREATED)
def create_book_from_isbn(payload: schemas.BookFromISBN, db: Session = Depends(get_db), user=Depends(get_current_user)):
    code = require_isbn(payload.isbn)
    if not payload.allow_duplicate and own_copy(db, user, code):
        raise HTTPException(status_code=409, detail="This book is already on your shelf")
    meta = metadata_for(db, user, code)
    book = BookModel(
        owner_id=user.id, isbn=code, is_public=payload.is_public,
        title=meta["title"][:300], author=meta.get("author") or "Unknown author",
        description=meta.get("description"), image_url=(meta.get("image_url") or "")[:1024] or None,
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    return serialize(db, [book], user)[0]


@router.get("/bulk/template")
def bulk_template():
    wb = Workbook()
    ws = wb.active
    ws.title = "Books"
    ws.append(["ISBN"])
    ws.column_dimensions["A"].width = 24
    for row in range(2, MAX_BULK_ROWS + 2):
        ws.cell(row=row, column=1).number_format = "@"  # keep ISBNs as text
    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="books-template.xlsx"'},
    )


def _read_rows(filename: str, data: bytes) -> list:
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > 20 * MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=400, detail="Spreadsheet is too large")
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            rows = []
            for row in wb.active.iter_rows(values_only=True):
                rows.append(list(row))
                if len(rows) > MAX_BULK_ROWS + 50:
                    break
            return rows
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=400, detail="Could not read that Excel file")
    if name.endswith(".csv") or name.endswith(".txt"):
        text = data.decode("utf-8-sig", errors="replace")
        return list(csv.reader(io.StringIO(text)))
    raise HTTPException(status_code=400, detail="Upload an .xlsx or .csv file")


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


@router.post("/bulk/parse", response_model=List[schemas.BulkRow])
def bulk_parse(file: UploadFile = File(...), user=Depends(get_current_user)):
    """Extract ISBNs from a spreadsheet. The client then adds them one by one,
    so a long import shows progress and never hits a request timeout."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File is larger than 2 MB")
    rows = _read_rows(file.filename, data)

    column, start = 0, 0
    if rows:
        header = [_cell_text(c).lower() for c in rows[0]]
        match = next((i for i, h in enumerate(header) if "isbn" in h), None)
        if match is not None:
            column, start = match, 1

    out, seen = [], set()
    for number, row in enumerate(rows[start:], start=start + 1):
        raw = _cell_text(row[column]) if column < len(row) else ""
        if not raw:
            continue
        if len(out) >= MAX_BULK_ROWS:
            raise HTTPException(status_code=400, detail=f"At most {MAX_BULK_ROWS} books per upload")
        entry = {"row": number, "raw": raw[:40]}
        # Excel may have dropped the leading zero of a numeric ISBN-10
        candidate = raw.zfill(10) if raw.isdigit() and len(raw) in (8, 9) else raw
        if "E+" in raw.upper():
            entry["error"] = "Number was rounded by Excel. Format the column as Text."
        elif not isbn_lib.is_valid_isbn(candidate):
            entry["error"] = "Not a valid ISBN"
        else:
            code = isbn_lib.to_isbn13(candidate)
            if code in seen:
                entry["error"] = "Repeated in this file"
            else:
                seen.add(code)
                entry["isbn"] = code
        out.append(entry)
    if not out:
        raise HTTPException(status_code=400, detail="No ISBNs found. Put them in a column headed ISBN.")
    return out


@router.get("/me", response_model=List[schemas.BookOut])
def list_my_books(db: Session = Depends(get_db), user=Depends(get_current_user)):
    books = (
        db.query(BookModel).options(joinedload(BookModel.owner))
        .filter(BookModel.owner_id == user.id)
        .order_by(BookModel.created_at.desc(), BookModel.title)
        .all()
    )
    return serialize(db, books, user)


@router.get("/discover", response_model=List[schemas.BookOut])
def discover(
    query: Optional[str] = None,
    community_id: Optional[UUID] = None,
    owner_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    q = visible_to_others(db, user)
    if owner_id:
        q = q.filter(BookModel.owner_id == owner_id)
    if community_id:
        if not db.get(CommunityMembership, (user.id, community_id)):
            raise HTTPException(status_code=403, detail="You are not a member of this community")
        q = q.filter(BookModel.owner_id.in_(
            db.query(CommunityMembership.user_id).filter(CommunityMembership.community_id == community_id)
        ))
    term = (query or "").strip()
    if term:
        like = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions = [c.ilike(like, escape="\\") for c in (
            BookModel.title, BookModel.author, BookModel.isbn,
            UserModel.username, UserModel.first_name, UserModel.last_name,
        )]
        if isbn_lib.is_valid_isbn(term):
            conditions.append(BookModel.isbn.in_(isbn_lib.isbn_variants(term)))
        q = q.filter(or_(*conditions))
    books = q.order_by(BookModel.created_at.desc(), BookModel.title).limit(500).all()
    return serialize(db, books, user)


@router.get("/borrowed", response_model=List[schemas.BookOut])
def list_borrowed_books(db: Session = Depends(get_db), user=Depends(get_current_user)):
    ids = db.query(BorrowRequest.book_id).filter(
        BorrowRequest.requester_id == user.id, BorrowRequest.status.in_(OUT)
    )
    books = db.query(BookModel).options(joinedload(BookModel.owner)).filter(BookModel.id.in_(ids)).all()
    return serialize(db, books, user)


@router.get("/{book_id}", response_model=schemas.BookOut)
def get_book(book_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    book = db.query(BookModel).filter(BookModel.id == book_id).first()
    if not book or (
        book.owner_id != user.id
        and not (book.is_public and shares_community(db, user.id, book.owner_id))
    ):
        raise HTTPException(status_code=404, detail="Book not found")
    return serialize(db, [book], user)[0]


@router.put("/{book_id}", response_model=schemas.BookOut)
def update_book(
    book_id: UUID, payload: schemas.BookUpdate, tasks: BackgroundTasks,
    db: Session = Depends(get_db), user=Depends(get_current_user),
):
    book = get_own_book(db, book_id, user)
    changes = payload.model_dump(exclude_unset=True)
    for required in ("title", "is_public"):
        if changes.get(required, "") is None:
            changes.pop(required)
    if "author" in changes:
        changes["author"] = changes["author"] or "Unknown author"
    if "isbn" in changes:
        new = changes["isbn"] or ""
        # an untouched legacy value must not block editing other fields
        changes["isbn"] = require_isbn(new) if new and new != book.isbn else new

    hiding = book.is_public and changes.get("is_public") is False
    for field, value in changes.items():
        setattr(book, field, value)

    if hiding:
        for req in db.query(BorrowRequest).filter(
            BorrowRequest.book_id == book.id, BorrowRequest.status == "pending"
        ):
            req.status = "rejected"
            notify(db, tasks, req.requester_id, f"Request declined: {book.title}",
                   "The owner has made this book private.", "/activity?tab=borrowing")
    db.commit()
    db.refresh(book)
    return serialize(db, [book], user)[0]


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: UUID, tasks: BackgroundTasks, db: Session = Depends(get_db), user=Depends(get_current_user),
):
    book = get_own_book(db, book_id, user)
    requests = db.query(BorrowRequest).filter(BorrowRequest.book_id == book.id).all()
    if any(r.status in OUT for r in requests):
        raise HTTPException(status_code=409, detail="This book is lent out. Mark it returned before removing it.")
    for req in requests:
        if req.status in ("pending", "approved"):
            notify(db, tasks, req.requester_id, f"No longer available: {book.title}",
                   "The owner removed this book.", "/activity?tab=borrowing")
    db.delete(book)
    db.commit()
