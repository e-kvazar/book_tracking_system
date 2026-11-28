import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db import make_sessionmaker
from app.main import app
from app.services import book as book_service

T1 = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
T2 = datetime(2026, 1, 2, 10, 0, tzinfo=UTC)


def set_now(monkeypatch, ts):
    monkeypatch.setattr(book_service, "now", lambda: ts)


async def create(client, title="Dune", author="Frank Herbert", **extra):
    return await client.post("/books", json={"title": title, "author": author, **extra})


async def test_create_returns_201_and_book(client):
    r = await create(client, title="  Dune ", author=" Frank Herbert  ")
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {
        "id", "title", "author", "status", "started_at", "finished_at", "created_at", "updated_at",
    }
    uuid.UUID(body["id"])
    assert body["title"] == "Dune"
    assert body["author"] == "Frank Herbert"
    assert body["status"] == "want_to_read"
    assert body["started_at"] is None and body["finished_at"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "author": "A"},
        {"title": "   ", "author": "A"},
        {"title": "T", "author": "\t "},
        {"title": "T"},
        {"title": "x" * 301, "author": "A"},
        {"title": "T", "author": "A", "status": "lost"},
    ],
)
async def test_create_invalid_returns_422(client, payload):
    assert (await client.post("/books", json=payload)).status_code == 422


async def test_create_rejects_extra_fields(client):
    assert (await create(client, rating=5)).status_code == 422


# Over-length is already stopped by varchar(N); blank-after-trim is what only the CHECK catches.
@pytest.mark.parametrize("title, author", [("   ", "A"), ("T", "   "), ("", "A")])
async def test_db_rejects_bad_length_after_trim(engine, title, author):
    # Bypasses the API: the CHECK constraints are the last line of defence.
    with pytest.raises(IntegrityError, match="ck_books_"):
        async with engine.begin() as conn:
            await conn.execute(
                text("INSERT INTO books (title, author) VALUES (:t, :a)"), {"t": title, "a": author}
            )


async def test_create_uses_one_clock(client):
    body = (await create(client, status="reading")).json()
    assert body["started_at"] == body["created_at"] == body["updated_at"]
    body = (await create(client, title="B", status="finished")).json()
    assert body["finished_at"] == body["created_at"] == body["updated_at"]


async def test_duplicate_ignores_case_and_spaces(client):
    assert (await create(client)).status_code == 201
    r = await create(client, title="  dUNE ", author="frank herbert ")
    assert r.status_code == 409
    assert r.json() == {"detail": "This book is already on your shelf."}


async def test_list_sorted_newest_first(client):
    for title in ("A", "B", "C"):
        await create(client, title=title)
    r = await client.get("/books")
    assert r.status_code == 200
    assert [b["title"] for b in r.json()["items"]] == ["C", "B", "A"]


async def test_filter_by_status(client):
    await create(client, title="A")
    await create(client, title="B", status="reading")
    r = await client.get("/books", params={"status": "reading"})
    assert [b["title"] for b in r.json()["items"]] == ["B"]


async def test_filter_invalid_status_returns_422(client):
    assert (await client.get("/books", params={"status": "lost"})).status_code == 422


async def create_many(client, monkeypatch, n, status="want_to_read", prefix="B"):
    # Distinct created_at per book so the expected order is unambiguous.
    for i in range(n):
        set_now(monkeypatch, T1 + timedelta(minutes=i))
        assert (await create(client, title=f"{prefix}{i:02}", status=status)).status_code == 201


def titles(r):
    return [b["title"] for b in r.json()["items"]]


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 7}, {"limit": -1}, {"offset": -1}, {"limit": "x"}, {"offset": "1.5"}],
)
async def test_list_pagination_bounds_return_422(client, params):
    assert (await client.get("/books", params=params)).status_code == 422


@pytest.mark.parametrize("limit", [1, 6])
async def test_list_accepts_limit_bounds(client, monkeypatch, limit):
    await create_many(client, monkeypatch, 7)
    r = await client.get("/books", params={"limit": limit})
    assert r.status_code == 200
    body = r.json()
    assert (len(body["items"]), body["total"], body["limit"], body["offset"]) == (limit, 7, limit, 0)


async def test_list_defaults_are_applied_and_echoed(client):
    r = await client.get("/books")
    assert r.json() == {"items": [], "total": 0, "limit": 6, "offset": 0}


async def test_contract_example_14_books_offset_12(client, monkeypatch):
    await create_many(client, monkeypatch, 14)
    r = await client.get("/books", params={"offset": 12})
    body = r.json()
    assert (r.status_code, body["total"], body["limit"], body["offset"]) == (200, 14, 6, 12)
    assert titles(r) == ["B01", "B00"]  # oldest two


async def test_pages_do_not_overlap_and_follow_sort(client, monkeypatch):
    await create_many(client, monkeypatch, 8)
    p1 = titles(await client.get("/books", params={"limit": 6}))
    p2 = titles(await client.get("/books", params={"limit": 6, "offset": 6}))
    assert p1 + p2 == [f"B{i:02}" for i in range(7, -1, -1)]


async def test_filter_then_paginate_and_total_is_filtered_count(client, monkeypatch):
    await create_many(client, monkeypatch, 3, prefix="W")  # noise: not reading
    await create_many(client, monkeypatch, 8, status="reading", prefix="R")
    p1 = await client.get("/books", params={"status": "reading"})
    p2 = await client.get("/books", params={"status": "reading", "offset": 6})
    assert p1.json()["total"] == p2.json()["total"] == 8
    assert titles(p1) == ["R07", "R06", "R05", "R04", "R03", "R02"]
    assert titles(p2) == ["R01", "R00"]
    assert (await client.get("/books")).json()["total"] == 11


@pytest.mark.parametrize("offset", [3, 10])
async def test_offset_at_or_past_end_returns_empty_page(client, monkeypatch, offset):
    await create_many(client, monkeypatch, 3)
    r = await client.get("/books", params={"offset": offset})
    assert r.status_code == 200
    assert r.json() == {"items": [], "total": 3, "limit": 6, "offset": offset}


async def test_create_with_reading_and_finished(client, monkeypatch):
    set_now(monkeypatch, T1)
    reading = (await create(client, title="A", status="reading")).json()
    assert (reading["started_at"], reading["finished_at"]) == ("2026-01-01T10:00:00Z", None)
    finished = (await create(client, title="B", status="finished")).json()
    assert (finished["started_at"], finished["finished_at"]) == (None, "2026-01-01T10:00:00Z")


async def patch(client, book_id, status):
    return await client.patch(f"/books/{book_id}", json={"status": status})


async def test_transition_to_reading_sets_started_and_clears_finished(client, monkeypatch):
    set_now(monkeypatch, T1)
    book = (await create(client, status="finished")).json()
    set_now(monkeypatch, T2)
    body = (await patch(client, book["id"], "reading")).json()
    assert body["status"] == "reading"
    assert body["started_at"] == "2026-01-02T10:00:00Z"
    assert body["finished_at"] is None


async def test_transition_to_reading_keeps_existing_started(client, monkeypatch):
    set_now(monkeypatch, T1)
    book = (await create(client, status="reading")).json()
    await patch(client, book["id"], "finished")
    set_now(monkeypatch, T2)
    body = (await patch(client, book["id"], "reading")).json()
    assert body["started_at"] == "2026-01-01T10:00:00Z"
    assert body["finished_at"] is None


async def test_transition_to_finished_sets_finished_keeps_started(client, monkeypatch):
    set_now(monkeypatch, T1)
    book = (await create(client, status="reading")).json()
    set_now(monkeypatch, T2)
    body = (await patch(client, book["id"], "finished")).json()
    assert body["status"] == "finished"
    assert body["started_at"] == "2026-01-01T10:00:00Z"
    assert body["finished_at"] == "2026-01-02T10:00:00Z"
    assert body["updated_at"] == "2026-01-02T10:00:00Z"


async def test_transition_to_finished_from_want_to_read_leaves_started_null(client, monkeypatch):
    set_now(monkeypatch, T1)
    book = (await create(client)).json()
    body = (await patch(client, book["id"], "finished")).json()
    assert body["started_at"] is None
    assert body["finished_at"] == "2026-01-01T10:00:00Z"


async def test_transition_to_want_to_read_clears_both(client, monkeypatch):
    set_now(monkeypatch, T1)
    book = (await create(client, status="reading")).json()
    await patch(client, book["id"], "finished")
    body = (await patch(client, book["id"], "want_to_read")).json()
    assert body["status"] == "want_to_read"
    assert body["started_at"] is None and body["finished_at"] is None


async def test_same_status_is_noop(client, monkeypatch):
    set_now(monkeypatch, T1)
    before = (await create(client, status="reading")).json()
    set_now(monkeypatch, T2)
    after = (await patch(client, before["id"], "reading")).json()
    assert after == before


async def test_patch_rejects_extra_fields(client):
    book = (await create(client)).json()
    r = await client.patch(f"/books/{book['id']}", json={"status": "reading", "title": "X"})
    assert r.status_code == 422


async def test_patch_unknown_id_returns_404(client):
    r = await patch(client, uuid.uuid4(), "reading")
    assert r.status_code == 404
    assert r.json() == {"detail": "Book not found."}


async def test_delete_returns_204_and_book_is_gone(client):
    book = (await create(client)).json()
    r = await client.delete(f"/books/{book['id']}")
    assert r.status_code == 204
    assert r.content == b""
    assert (await client.get("/books")).json() == {"items": [], "total": 0, "limit": 6, "offset": 0}


async def test_delete_unknown_id_returns_404(client):
    r = await client.delete(f"/books/{uuid.uuid4()}")
    assert r.status_code == 404
    assert r.json() == {"detail": "Book not found."}


async def test_health(client):
    r = await client.get("/health")
    assert (r.status_code, r.json()) == (200, {"status": "ok"})


async def test_ready(client):
    r = await client.get("/health/ready")
    assert (r.status_code, r.json()) == (200, {"status": "ok"})


async def test_ready_returns_503_when_db_down(client):
    dead = create_async_engine("postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none")
    app.state.engine = dead
    r = await client.get("/health/ready")
    await dead.dispose()
    assert r.status_code == 503
    assert r.json() == {"detail": "Database unavailable."}


@pytest.mark.parametrize("method, path", [("GET", "/books"), ("POST", "/books")])
async def test_book_endpoints_return_503_when_db_down(client, method, path):
    dead = create_async_engine("postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none")
    app.state.sessionmaker = make_sessionmaker(dead)
    r = await client.request(method, path, json={"title": "T", "author": "A"})
    await dead.dispose()
    assert r.status_code == 503
    assert r.json() == {"detail": "Database unavailable."}


async def test_other_db_errors_are_not_masked_as_503(client, monkeypatch):
    async def boom(*_):
        raise ProgrammingError("SELECT nope", {}, Exception("bug"))

    monkeypatch.setattr(book_service.BookService, "list", boom)
    with pytest.raises(ProgrammingError):  # ASGITransport re-raises what would be a 500
        await client.get("/books")
