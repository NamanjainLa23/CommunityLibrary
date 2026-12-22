import logging
import os
import re
from typing import Dict, Optional

import httpx

log = logging.getLogger(__name__)

GOOGLE_BOOKS_URL = "https://www.googleapis.com/books/v1/volumes"
OPEN_LIBRARY_URL = "https://openlibrary.org/api/books"


class LookupUnavailable(Exception):
    """No metadata provider could be reached (distinct from 'book not found')."""


def normalise_isbn(isbn) -> str:
    if not isbn:
        return ""
    return re.sub(r"[^0-9Xx]", "", str(isbn)).upper()


def _isbn13_check(first12: str) -> str:
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first12))
    return str((10 - total % 10) % 10)


def is_valid_isbn(isbn: str) -> bool:
    s = normalise_isbn(isbn)
    if len(s) == 13:
        return s.isdigit() and s.startswith(("978", "979")) and _isbn13_check(s[:12]) == s[12]
    if len(s) == 10:
        if not s[:9].isdigit():
            return False
        total = sum(int(d) * (10 - i) for i, d in enumerate(s[:9]))
        total += 10 if s[9] == "X" else int(s[9])
        return total % 11 == 0
    return False


def to_isbn13(isbn: str) -> str:
    s = normalise_isbn(isbn)
    if len(s) == 10 and s[:9].isdigit():
        core = "978" + s[:9]
        return core + _isbn13_check(core)
    return s


def isbn_variants(isbn: str) -> list:
    """ISBN-13 and, for 978 books, the equivalent ISBN-10."""
    s13 = to_isbn13(isbn)
    out = {normalise_isbn(isbn), s13}
    if len(s13) == 13 and s13.startswith("978"):
        core = s13[3:12]
        check = (11 - sum(int(d) * (10 - i) for i, d in enumerate(core)) % 11) % 11
        out.add(core + ("X" if check == 10 else str(check)))
    return [v for v in out if v]


def _https(url: Optional[str]) -> Optional[str]:
    return url.replace("http://", "https://", 1) if url else url


def fetch_google(isbn: str) -> Optional[Dict]:
    params = {"q": f"isbn:{isbn}"}
    key = os.getenv("GOOGLE_BOOKS_API_KEY")
    if key:
        params["key"] = key
    resp = httpx.get(GOOGLE_BOOKS_URL, params=params, timeout=8)
    resp.raise_for_status()
    items = resp.json().get("items") or []
    if not items:
        return None
    info = items[0].get("volumeInfo", {})
    images = info.get("imageLinks") or {}
    return {
        "title": info.get("title"),
        "author": ", ".join(info.get("authors") or []) or None,
        "description": info.get("description"),
        "image_url": _https(images.get("thumbnail") or images.get("smallThumbnail")),
    }


def fetch_openlibrary(isbn: str) -> Optional[Dict]:
    resp = httpx.get(
        OPEN_LIBRARY_URL,
        params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"},
        timeout=8,
    )
    resp.raise_for_status()
    book = resp.json().get(f"ISBN:{isbn}")
    if not book:
        return None
    cover = book.get("cover") or {}
    notes = book.get("notes")
    return {
        "title": book.get("title"),
        "author": ", ".join(a["name"] for a in book.get("authors") or []) or None,
        "description": notes if isinstance(notes, str) else book.get("subtitle"),
        "image_url": _https(cover.get("large") or cover.get("medium") or cover.get("small")),
    }


def fetch_book_by_isbn(isbn: str) -> Optional[Dict]:
    """Google Books first, Open Library as fallback."""
    failures = 0
    for provider in (fetch_google, fetch_openlibrary):
        try:
            meta = provider(isbn)
        except Exception as exc:  # network, quota, malformed response
            # not logging the exception text: it can contain the API key in the URL
            log.warning("%s failed: %s", provider.__name__, type(exc).__name__)
            failures += 1
            continue
        if meta and meta.get("title"):
            return meta
    if failures:
        raise LookupUnavailable()
    return None
