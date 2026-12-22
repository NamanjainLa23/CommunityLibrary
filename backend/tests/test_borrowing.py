def mine(person, path="/books/me"):
    return person.get(path).json()


def test_full_cycle(pair):
    owner, borrower = pair
    book = owner.add_book()
    req = borrower.borrow(book).json()
    assert req["status"] == "pending" and req["contact_mobile"] is None
    assert any("Borrow request" in n["title"] for n in mine(owner, "/notifications"))
    assert owner.get("/notifications/summary").json()["lending"] == 1

    assert owner.move(req["id"], "approved").json()["contact_mobile"] == borrower.mobile
    assert mine(borrower, "/borrow_requests/me")[0]["contact_mobile"] == owner.mobile
    assert owner.move(req["id"], "completed").status_code == 200

    shelf = mine(owner)  # lent books stay on the owner's shelf
    assert shelf[0]["lent_to"] == "Borrower" and shelf[0]["available"] is False
    assert [b["id"] for b in mine(borrower, "/books/borrowed")] == [book["id"]]

    assert borrower.move(req["id"], "return_requested").status_code == 200
    assert mine(owner)[0]["loan_status"] == "return_requested"
    assert any("Return requested" in n["title"] for n in mine(owner, "/notifications"))
    done = owner.move(req["id"], "returned").json()
    assert done["status"] == "returned" and done["contact_mobile"] is None
    assert mine(owner)[0]["available"] is True
    assert mine(borrower, "/books/borrowed") == []
    assert borrower.borrow(book).status_code == 201  # can borrow again


def test_wrong_actor_and_illegal_moves(pair, make):
    owner, borrower = pair
    req = borrower.borrow(owner.add_book()).json()
    stranger = make("stranger")
    assert stranger.move(req["id"], "approved").status_code == 404
    assert borrower.move(req["id"], "approved").status_code == 403
    assert owner.move(req["id"], "cancelled").status_code == 403
    for bad in ("completed", "returned", "nonsense"):
        assert owner.move(req["id"], bad).status_code == 400
    owner.move(req["id"], "approved")
    owner.move(req["id"], "completed")
    assert borrower.move(req["id"], "returned").status_code == 403
    assert owner.move(req["id"], "return_requested").status_code == 403
    assert borrower.move(req["id"], "cancelled").status_code == 400


def test_withdraw_return_and_direct_return(pair):
    owner, borrower = pair
    req = borrower.borrow(owner.add_book()).json()
    owner.move(req["id"], "approved")
    owner.move(req["id"], "completed")
    borrower.move(req["id"], "return_requested")
    assert borrower.move(req["id"], "completed").status_code == 200
    assert owner.move(req["id"], "returned").status_code == 200


def test_return_keeps_privacy_setting(pair):
    owner, borrower = pair
    book = owner.add_book()
    req = borrower.borrow(book).json()
    owner.move(req["id"], "approved")
    owner.move(req["id"], "completed")
    owner.put(f"/books/{book['id']}", json={"is_public": False})
    owner.move(req["id"], "returned")
    assert mine(owner)[0]["is_public"] is False


def test_one_copy_one_borrower(pair, make):
    owner, first = pair
    cid = mine(owner, "/communities/me")[0]["id"]
    second, third = make("second"), make("third")
    owner.admit(cid, second)
    owner.admit(cid, third)
    book = owner.add_book()
    a, b = first.borrow(book).json(), second.borrow(book).json()
    assert first.borrow(book).status_code == 400
    assert mine(owner)[0]["pending_requests"] == 2
    assert owner.move(a["id"], "approved").status_code == 200
    assert owner.move(b["id"], "approved").status_code == 409
    assert third.borrow(book).status_code == 409
    assert first.move(a["id"], "cancelled").status_code == 200
    assert owner.move(b["id"], "approved").status_code == 200


def test_own_book(pair):
    owner, _ = pair
    assert owner.borrow(owner.add_book()).status_code == 400


def test_delete_rules(pair):
    owner, borrower = pair
    book = owner.add_book()
    req = borrower.borrow(book).json()
    owner.move(req["id"], "approved")
    owner.move(req["id"], "completed")
    assert owner.delete(f"/books/{book['id']}").status_code == 409
    owner.move(req["id"], "returned")
    assert owner.delete(f"/books/{book['id']}").status_code == 204  # used to crash with history
    assert mine(borrower, "/borrow_requests/me") == []


def test_hiding_declines_pending(pair):
    owner, borrower = pair
    book = owner.add_book()
    borrower.borrow(book)
    owner.put(f"/books/{book['id']}", json={"is_public": False})
    assert mine(borrower, "/borrow_requests/me")[0]["status"] == "rejected"
    assert any("private" in n["body"] for n in mine(borrower, "/notifications"))


def test_read_all(pair):
    owner, borrower = pair
    borrower.borrow(owner.add_book())
    assert owner.get("/notifications/summary").json()["unread"] > 0
    owner.post("/notifications/read-all")
    assert owner.get("/notifications/summary").json()["unread"] == 0
