from uuid import UUID

from app.models.community import Community
from app.models.user import User


def test_anyone_can_create_and_becomes_admin(make):
    me = make("myself")
    cid = me.create_community("  Maple   Court ")
    detail = me.get(f"/communities/{cid}").json()
    assert detail["name"] == "Maple Court" and detail["role"] == "admin" and detail["can_manage"]
    assert me.post("/communities", json={"name": "maple court"}).status_code == 400
    assert me.post("/communities", json={"name": "  a "}).status_code == 422


def test_join_reject_cancel(make):
    admin, person = make("admin"), make("person")
    cid = admin.create_community()
    assert person.post(f"/communities/{cid}/join").status_code == 200
    assert person.post(f"/communities/{cid}/join").status_code == 400
    assert admin.get("/notifications/summary").json()["communities"] == 1
    assert person.delete(f"/communities/{cid}/join").status_code == 200
    assert person.delete(f"/communities/{cid}/join").status_code == 404

    person.post(f"/communities/{cid}/join")
    req = admin.get("/communities/join-requests").json()[0]
    url = f"/communities/{cid}/join-requests/{req['id']}"
    assert person.patch(url, json={"status": "approved"}).status_code == 403
    assert admin.patch(url, json={"status": "maybe"}).status_code == 422
    assert admin.patch(url, json={"status": "rejected"}).status_code == 200
    assert admin.patch(url, json={"status": "approved"}).status_code == 409
    assert person.post(f"/communities/{cid}/join").status_code == 200  # may ask again
    assert admin.post(f"/communities/{cid}/join").status_code == 400


def test_admin_cannot_decide_other_communities_requests(make):
    a, b, person = make("anna"), make("ben"), make("person")
    mine, theirs = a.create_community("Alpha"), b.create_community("Beta")
    person.post(f"/communities/{theirs}/join")
    req = b.get(f"/communities/{theirs}/join-requests").json()[0]
    assert a.patch(f"/communities/{mine}/join-requests/{req['id']}", json={"status": "approved"}).status_code == 404
    assert a.patch(f"/communities/{theirs}/join-requests/{req['id']}", json={"status": "approved"}).status_code == 403


def test_site_admin_only_covers_communities_without_admin(make, db):
    boss, owner, person = make("boss"), make("owner"), make("person")
    db.get(User, UUID(boss.id)).is_admin = True
    seeded = Community(name="Seeded")
    db.add(seeded)
    db.commit()
    person.post(f"/communities/{seeded.id}/join")
    assert len(boss.get("/communities/join-requests").json()) == 1
    owned = owner.create_community("Owned")
    assert boss.get(f"/communities/{owned}/join-requests").status_code == 403


def test_leaving_and_roles(make):
    admin, member = make("admin"), make("member")
    cid = admin.create_community()
    admin.admit(cid, member)
    assert admin.post(f"/communities/{cid}/leave").status_code == 400
    assert admin.patch(f"/communities/{cid}/members/{admin.id}", json={"role": "member"}).status_code == 400
    assert member.patch(f"/communities/{cid}/members/{member.id}", json={"role": "admin"}).status_code == 403
    assert admin.patch(f"/communities/{cid}/members/{member.id}", json={"role": "admin"}).status_code == 200
    assert admin.delete(f"/communities/{cid}/members/{member.id}").status_code == 400
    assert admin.post(f"/communities/{cid}/leave").json() == {"status": "left", "community_deleted": False}
    assert member.post(f"/communities/{cid}/leave").json()["community_deleted"] is True
    assert member.get("/communities").json() == []


def test_removal_cancels_pending_requests(pair):
    owner, borrower = pair
    cid = owner.get("/communities/me").json()[0]["id"]
    borrower.borrow(owner.add_book())
    assert owner.delete(f"/communities/{cid}/members/{borrower.id}").status_code == 200
    assert borrower.get("/borrow_requests/me").json()[0]["status"] == "cancelled"
    assert borrower.get("/books/discover").json() == []
