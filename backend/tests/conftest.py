"""Tests run on a private in-memory SQLite database, so they cannot touch real data."""
import os
from itertools import count

# set before the app calls load_dotenv(), which never overrides existing values
os.environ["DB_URL_OVERRIDE"] = "sqlite://"
os.environ["SMTP_HOST"] = ""
os.environ["BREVO_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core import isbn as isbn_lib  # noqa: E402
from app.db import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402

_seq = count(1)


@pytest.fixture(autouse=True)
def fresh_db():
    """A new, empty in-memory database for every test."""
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    SessionLocal.configure(bind=engine)
    yield


@pytest.fixture(autouse=True)
def fake_lookup(monkeypatch):
    def google(code):
        if code.startswith("979"):
            return None
        return {"title": f"Book {code}", "author": None, "description": None, "image_url": None}

    monkeypatch.setattr(isbn_lib, "fetch_google", google)
    monkeypatch.setattr(isbn_lib, "fetch_openlibrary", lambda code: None)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


class Person:
    def __init__(self, client, name):
        n = next(_seq)
        self.client = client
        self.mobile = f"9{n:09d}"
        body = {"username": name, "email": f"{name}{n}@example.com", "mobile": self.mobile,
                "password": "password123", "first_name": name.title()}
        r = client.post("/api/auth/signup", json=body)
        assert r.status_code == 200, r.text
        self.id = r.json()["id"]
        r = client.post("/api/auth/login", json={"mobile": self.mobile, "password": "password123"})
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(self, path, **kw):
        return self.client.get("/api" + path, headers=self.headers, **kw)

    def post(self, path, **kw):
        return self.client.post("/api" + path, headers=self.headers, **kw)

    def patch(self, path, **kw):
        return self.client.patch("/api" + path, headers=self.headers, **kw)

    def put(self, path, **kw):
        return self.client.put("/api" + path, headers=self.headers, **kw)

    def delete(self, path):
        return self.client.delete("/api" + path, headers=self.headers)

    # shortcuts
    def add_book(self, title="Dune", **kw):
        r = self.post("/books/", json={"title": title, **kw})
        assert r.status_code == 201, r.text
        return r.json()

    def create_community(self, name="Maple Court"):
        r = self.post("/communities", json={"name": name})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def admit(self, community_id, person):
        assert person.post(f"/communities/{community_id}/join").status_code == 200
        pending = self.get(f"/communities/{community_id}/join-requests").json()
        req = next(r for r in pending if r["user_id"] == person.id)
        r = self.patch(f"/communities/{community_id}/join-requests/{req['id']}", json={"status": "approved"})
        assert r.status_code == 200, r.text

    def borrow(self, book):
        return self.post("/borrow_requests/", json={"book_id": book["id"]})

    def move(self, req_id, status):
        return self.patch(f"/borrow_requests/{req_id}/status", json={"status": status})


@pytest.fixture
def make(client):
    return lambda name: Person(client, name)


@pytest.fixture
def pair(make):
    """An owner and a borrower who share a community."""
    owner, borrower = make("owner"), make("borrower")
    owner.admit(owner.create_community(), borrower)
    return owner, borrower
