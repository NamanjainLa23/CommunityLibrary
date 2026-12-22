import pytest


def signup(client, **over):
    body = {"username": "asha", "email": "Asha@Example.com", "mobile": "98765 43210", "password": "password123", **over}
    return client.post("/api/auth/signup", json=body)


@pytest.mark.parametrize("over", [
    {"mobile": ""}, {"mobile": "abc"}, {"password": "short"}, {"password": "x" * 73},
    {"username": "a b"}, {"username": "  "}, {"email": "nope"},
])
def test_signup_validation(client, over):
    assert signup(client, **over).status_code == 422


@pytest.mark.parametrize("over", [
    {"username": "ASHA", "email": "b@x.com", "mobile": "9000000001"},
    {"username": "bina", "email": "asha@example.com", "mobile": "9000000001"},
    {"username": "bina", "email": "b@x.com", "mobile": "98765-43210"},
])
def test_signup_duplicates(client, over):
    assert signup(client).status_code == 200
    assert signup(client, **over).status_code == 400


def test_login_accepts_formatted_mobile(client):
    signup(client)
    ok = client.post("/api/auth/login", json={"mobile": "98765-43210", "password": "password123"})
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"mobile": "9876543210", "password": "nope"}).status_code == 401


@pytest.mark.parametrize("path", [
    "/api/books/me", "/api/books/discover", "/api/communities", "/api/users",
    "/api/users/me", "/api/notifications", "/api/borrow_requests/me",
])
def test_everything_needs_login(client, path):
    assert client.get(path).status_code in (401, 403)


def test_no_contact_details_for_other_users(pair):
    owner, borrower = pair
    cid = owner.get("/communities/me").json()[0]["id"]
    owner.add_book()
    for response in (borrower.get(f"/communities/{cid}"), borrower.get("/users"),
                     borrower.get(f"/communities/{cid}/books")):
        assert response.status_code == 200
        assert owner.mobile not in response.text and "@example.com" not in response.text


def test_outsiders_see_nothing(pair, make):
    owner, _ = pair
    cid = owner.get("/communities/me").json()[0]["id"]
    book = owner.add_book()
    stranger = make("stranger")
    assert stranger.get("/books/discover").json() == []
    assert stranger.get(f"/books/{book['id']}").status_code == 404
    assert stranger.borrow(book).status_code == 404
    assert stranger.get(f"/communities/{cid}/books").status_code == 403
    assert stranger.get(f"/books/discover?community_id={cid}").status_code == 403
    assert stranger.get(f"/communities/{cid}").json()["members"] == []


def test_private_books_are_invisible(pair):
    owner, borrower = pair
    book = owner.add_book(is_public=False)
    assert borrower.get("/books/discover").json() == []
    assert borrower.get(f"/books/{book['id']}").status_code == 404
    assert borrower.borrow(book).status_code == 404
    assert borrower.delete(f"/books/{book['id']}").status_code == 404
    assert owner.get(f"/books/{book['id']}").status_code == 200
