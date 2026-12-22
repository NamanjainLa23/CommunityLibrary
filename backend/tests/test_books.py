import io

from openpyxl import Workbook

from app.core import isbn as isbn_lib

ISBN13, ISBN10 = "9780306406157", "0306406152"


def test_isbn_helpers():
    assert isbn_lib.is_valid_isbn("978-0-306-40615-7")
    assert isbn_lib.is_valid_isbn("080442957X")
    assert not isbn_lib.is_valid_isbn("9780306406158")
    assert not isbn_lib.is_valid_isbn("1234567890123")
    assert isbn_lib.to_isbn13(ISBN10) == ISBN13
    assert set(isbn_lib.isbn_variants(ISBN13)) == {ISBN13, ISBN10}


def test_add_by_isbn_and_duplicates(make):
    me = make("myself")
    first = me.post("/books/by-isbn", json={"isbn": ISBN10})
    assert first.status_code == 201
    assert first.json()["isbn"] == ISBN13
    assert first.json()["author"] == "Unknown author"  # provider had none
    assert me.post("/books/by-isbn", json={"isbn": ISBN13}).status_code == 409
    assert me.post("/books/by-isbn", json={"isbn": ISBN13, "allow_duplicate": True}).status_code == 201
    assert me.get(f"/books/lookup?isbn={ISBN10}").json()["already_owned"] is True


def test_isbn_errors(make, monkeypatch):
    me = make("myself")
    for bad in ("", "abc", "9780306406158"):
        assert me.post("/books/by-isbn", json={"isbn": bad}).status_code == 400
    assert me.post("/books/by-isbn", json={"isbn": "9791234567896"}).status_code == 404

    def down(code):
        raise RuntimeError("quota")

    monkeypatch.setattr(isbn_lib, "fetch_google", down)
    assert me.post("/books/by-isbn", json={"isbn": ISBN13}).status_code == 503
    monkeypatch.setattr(isbn_lib, "fetch_openlibrary", lambda c: {"title": "Fallback"})
    assert me.post("/books/by-isbn", json={"isbn": ISBN13}).json()["title"] == "Fallback"


def test_private_metadata_is_not_copied(make):
    a, b = make("anna"), make("ben")
    a.add_book(title="My secret notes", isbn=ISBN13, is_public=False)
    assert b.post("/books/by-isbn", json={"isbn": ISBN13}).json()["title"] == f"Book {ISBN13}"


def test_manual_add_and_edit(make):
    me = make("myself")
    book = me.add_book()  # no author, no isbn: used to be a 500
    assert book["author"] == "Unknown author" and book["isbn"] == ""
    assert me.post("/books/", json={"title": "   "}).status_code == 422
    assert me.post("/books/", json={"title": "x", "isbn": "123"}).status_code == 400
    assert me.post("/books/", json={"title": "x", "image_url": "javascript:alert(1)"}).status_code == 422
    r = me.put(f"/books/{book['id']}", json={"title": None, "author": "", "is_public": False})
    assert r.status_code == 200
    assert (r.json()["title"], r.json()["author"], r.json()["is_public"]) == ("Dune", "Unknown author", False)
    # editing the title must not silently republish a private book
    assert me.put(f"/books/{book['id']}", json={"title": "Dune II"}).json()["is_public"] is False


def upload(me, name, data):
    return me.post("/books/bulk/parse", files={"file": (name, data)})


def test_bulk_xlsx(make):
    me = make("myself")
    wb = Workbook()
    ws = wb.active
    ws.append(["Title", "ISBN"])
    for value in (ISBN13, int(ISBN13), float(9780140328721), 306406152, "bad", None):
        ws.append(["x", value])
    buf = io.BytesIO()
    wb.save(buf)
    rows = upload(me, "books.xlsx", buf.getvalue()).json()
    assert [r.get("isbn") for r in rows] == [ISBN13, None, "9780140328721", None, None]
    assert [r["row"] for r in rows] == [2, 3, 4, 5, 6]
    assert "Repeated" in rows[1]["error"] and "Repeated" in rows[3]["error"]  # numeric ISBN-10 re-padded
    assert rows[4]["error"] == "Not a valid ISBN"


def test_bulk_csv_and_rejections(make):
    me = make("myself")
    rows = upload(me, "a.csv", f"\ufeff{ISBN13}\n9.78E+12\n".encode()).json()
    assert rows[0]["isbn"] == ISBN13 and "Excel" in rows[1]["error"]
    assert upload(me, "a.csv", b"ISBN\n").status_code == 400
    assert upload(me, "a.xls", b"x").status_code == 400
    assert upload(me, "a.xlsx", b"not a zip").status_code == 400
    assert upload(me, "a.csv", b"1\n" * 600).status_code == 400
    assert upload(me, "a.csv", b"1" * (2 * 1024 * 1024 + 1)).status_code == 400


def test_template(make):
    me = make("myself")
    data = me.get("/books/bulk/template").content
    assert upload(me, "t.xlsx", data).status_code == 400  # header only: nothing to import


def test_search(pair):
    owner, borrower = pair
    owner.add_book(title="100% Wool", isbn=ISBN13)
    owner.add_book(title="Emma")

    def titles(q):
        return [b["title"] for b in borrower.get("/books/discover", params={"query": q}).json()]

    assert titles("emm") == ["Emma"]
    assert titles("%") == ["100% Wool"]  # wildcard is literal
    assert titles(ISBN10) == ["100% Wool"]
    assert len(titles("owner")) == 2
    assert titles("zzz") == []
