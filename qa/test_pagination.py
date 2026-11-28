"""§4 pagination. The app DB may already hold books: expectations are computed from `total`
before/after, and rely on books created here being the newest (top of the list)."""
from datetime import datetime

import pytest

STATUSES = ("want_to_read", "reading", "finished")


def page(client, **params):
    r = client.get("/books", params=params)
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"items", "total", "limit", "offset"}
    return body


def total(client, **params):
    return page(client, limit=1, **params)["total"]


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 7}, {"limit": -1}, {"limit": "abc"}, {"limit": 2.5},
    {"offset": -1}, {"offset": "abc"}, {"offset": 1.5},
])
def test_bounds_422(client, params):
    r = client.get("/books", params=params)
    assert r.status_code == 422, (params, r.status_code, r.text)
    assert isinstance(r.json()["detail"], list)


@pytest.mark.parametrize("limit", [1, 6])
def test_limit_edges_ok(client, make_book, limit):
    for _ in range(limit):
        make_book()
    body = page(client, limit=limit)
    assert body["limit"] == limit and body["offset"] == 0
    assert len(body["items"]) == limit


def test_defaults_echoed(client, make_book):
    for _ in range(7):
        make_book()
    body = page(client)
    assert body["limit"] == 6 and body["offset"] == 0
    assert len(body["items"]) == 6
    assert body["total"] >= 7


def test_last_partial_page(client, make_book):
    # Contract example generalised: offset = total - 2 -> 2 items, total unchanged.
    make_book(), make_book()
    t = total(client)
    body = page(client, offset=t - 2)
    assert body == {**body, "total": t, "limit": 6, "offset": t - 2}
    assert len(body["items"]) == 2


def test_pages_cover_all_without_overlap_in_order(client, make_book):
    mine = [make_book().json()["id"] for _ in range(14)]  # 3 pages of own books (6+6+2)
    t = total(client)
    ids, created = [], []
    for off in range(0, t, 6):
        body = page(client, offset=off)
        assert body["total"] == t
        assert len(body["items"]) == min(6, t - off)
        ids += [b["id"] for b in body["items"]]
        created += [datetime.fromisoformat(b["created_at"].replace("Z", "+00:00")) for b in body["items"]]
    assert len(ids) == len(set(ids)) == t, "pages overlap or skip books"
    assert created == sorted(created, reverse=True), "not newest first across pages"
    assert ids[:14] == mine[::-1], "own books must be the 14 newest, in order"


def test_offset_equal_and_beyond_total(client, make_book):
    make_book()
    t = total(client)
    for off in (t, t + 100):
        body = page(client, offset=off)
        assert body["items"] == [] and body["total"] == t and body["offset"] == off


def test_total_after_filter_and_filter_then_paginate(client, make_book):
    before = {s: total(client, status=s) for s in STATUSES}
    all_before = total(client)
    fin = [make_book(status="finished").json()["id"] for _ in range(7)]
    make_book(status="reading"), make_book(status="reading")  # interleaved non-matching books
    after = {s: total(client, status=s) for s in STATUSES}
    assert after == {**before, "finished": before["finished"] + 7, "reading": before["reading"] + 2}
    assert total(client) == all_before + 9

    p1 = page(client, status="finished")
    p2 = page(client, status="finished", offset=6)
    assert p1["total"] == p2["total"] == after["finished"]
    items = p1["items"] + p2["items"]
    assert all(b["status"] == "finished" for b in items)
    # filter first, then paginate: the 7 newest finished books are ours, split 6 + 1
    assert [b["id"] for b in items][:7] == fin[::-1]
    assert len(p1["items"]) == 6


def test_status_change_moves_book_between_filtered_totals(client, make_book):
    b = make_book().json()
    w, r = total(client, status="want_to_read"), total(client, status="reading")
    assert client.patch(f"/books/{b['id']}", json={"status": "reading"}).status_code == 200
    assert total(client, status="want_to_read") == w - 1
    assert total(client, status="reading") == r + 1


def test_delete_updates_total(client, make_book):
    b = make_book().json()
    t = total(client)
    assert client.delete(f"/books/{b['id']}").status_code == 204
    assert total(client) == t - 1
