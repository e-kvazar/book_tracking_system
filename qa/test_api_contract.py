import uuid
from datetime import datetime

from conftest import uniq

FIELDS = {"id", "title", "author", "status", "started_at", "finished_at", "created_at", "updated_at"}


def parse_ts(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    assert dt.tzinfo is not None, s
    return dt


def test_create_book_shape(make_book):
    r = make_book()
    assert r.status_code == 201, r.text
    b = r.json()
    assert set(b) == FIELDS
    uuid.UUID(b["id"])
    assert b["status"] == "want_to_read"
    assert b["started_at"] is None and b["finished_at"] is None
    parse_ts(b["created_at"])
    parse_ts(b["updated_at"])


def test_list_contains_and_newest_first(client, make_book):
    ids = [make_book().json()["id"] for _ in range(3)]
    listed = [b["id"] for b in client.get("/books").json()["items"]]
    assert all(i in listed for i in ids)
    positions = [listed.index(i) for i in ids]
    assert positions == sorted(positions, reverse=True), "newest must come first"


def test_filter_by_status(client, make_book):
    reading = make_book(status="reading").json()["id"]
    other = make_book().json()["id"]
    r = client.get("/books", params={"status": "reading"})
    assert r.status_code == 200
    books = r.json()["items"]
    assert all(b["status"] == "reading" for b in books)
    ids = [b["id"] for b in books]
    assert reading in ids and other not in ids


def test_filter_bogus_status_422(client):
    assert client.get("/books", params={"status": "bogus"}).status_code == 422


def test_patch_status(client, make_book):
    b = make_book().json()
    r = client.patch(f"/books/{b['id']}", json={"status": "reading"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == FIELDS
    assert body["id"] == b["id"] and body["status"] == "reading"


def test_delete(client, make_book):
    b = make_book().json()
    assert client.delete(f"/books/{b['id']}").status_code == 204
    assert b["id"] not in [x["id"] for x in client.get("/books").json()["items"]]
    r = client.delete(f"/books/{b['id']}")
    assert r.status_code == 404
    assert r.json() == {"detail": "Book not found."}


def test_patch_unknown_404(client):
    r = client.patch(f"/books/{uuid.uuid4()}", json={"status": "reading"})
    assert r.status_code == 404
    assert r.json() == {"detail": "Book not found."}


def test_patch_extra_field_422(client, make_book):
    b = make_book().json()
    r = client.patch(f"/books/{b['id']}", json={"status": "reading", "title": "x"})
    assert r.status_code == 422
    r = client.patch(f"/books/{b['id']}", json={"title": "x"})
    assert r.status_code == 422


def test_patch_invalid_status_and_bad_id_422(client, make_book):
    b = make_book().json()
    assert client.patch(f"/books/{b['id']}", json={"status": "bogus"}).status_code == 422
    assert client.patch("/books/not-a-uuid", json={"status": "reading"}).status_code == 422


def test_validation_errors_422(client):
    bad = [
        {"author": "A"},
        {"title": uniq()},
        {"title": "   ", "author": "A"},
        {"title": uniq(), "author": "   "},
        {"title": "x" * 301, "author": "A"},
        {"title": uniq(), "author": "a" * 201},
        {"title": uniq(), "author": "A", "status": "bogus"},
    ]
    for body in bad:
        r = client.post("/books", json=body)
        assert r.status_code == 422, (body, r.status_code, r.text)


def test_max_lengths_accepted(make_book):
    r = make_book(title="t" * 296 + uuid.uuid4().hex[:4])
    assert r.status_code == 201 and len(r.json()["title"]) == 300
    r = make_book(author="a" * 196 + uuid.uuid4().hex[:4])
    assert r.status_code == 201 and len(r.json()["author"]) == 200


def test_length_checked_after_trim(make_book):
    # 300 chars + surrounding spaces must be accepted (1-300 chars *after trim*)
    title = "t" * 296 + uuid.uuid4().hex[:4]
    r = make_book(title=f"  {title}  ")
    assert r.status_code == 201, r.text
    assert r.json()["title"] == title


def test_whitespace_trimmed(make_book):
    t = uniq("Dune")
    r = make_book(title=f"  {t}  ", author="  Frank Herbert  ")
    assert r.status_code == 201
    assert r.json()["title"] == t
    assert r.json()["author"] == "Frank Herbert"


def test_health(client):
    for path in ("/health", "/health/ready"):
        r = client.get(path)
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


def test_post_extra_field_422(client):
    # §4: POST rejects unknown fields (incl. client-sent timestamps, §2)
    for extra in ({"rating": 5}, {"started_at": "2020-01-01T00:00:00Z"}, {"id": str(uuid.uuid4())}):
        r = client.post("/books", json={"title": uniq(), "author": "A", **extra})
        assert r.status_code == 422, (extra, r.status_code, r.text)
