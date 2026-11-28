import pytest


def patch(client, book_id, status):
    r = client.patch(f"/books/{book_id}", json={"status": status})
    assert r.status_code == 200, r.text
    return r.json()


def test_want_to_reading(client, make_book):
    b = make_book().json()
    b = patch(client, b["id"], "reading")
    assert b["started_at"] is not None and b["finished_at"] is None


def test_reading_to_finished(client, make_book):
    b = make_book(status="reading").json()
    started = b["started_at"]
    b = patch(client, b["id"], "finished")
    assert b["started_at"] == started and b["finished_at"] is not None


def test_finished_to_reading(client, make_book):
    b = make_book(status="reading").json()
    started = b["started_at"]
    patch(client, b["id"], "finished")
    b = patch(client, b["id"], "reading")
    assert b["started_at"] == started and b["finished_at"] is None


@pytest.mark.parametrize("start", ["reading", "finished"])
def test_any_to_want_to_read(client, make_book, start):
    b = make_book(status="reading").json()
    if start == "finished":
        patch(client, b["id"], "finished")
    b = patch(client, b["id"], "want_to_read")
    assert b["started_at"] is None and b["finished_at"] is None


def test_want_to_finished(client, make_book):
    b = make_book().json()
    b = patch(client, b["id"], "finished")
    assert b["started_at"] is None and b["finished_at"] is not None


@pytest.mark.parametrize("status", ["want_to_read", "reading", "finished"])
def test_same_status_noop(client, make_book, status):
    b = make_book(status=status).json()
    again = patch(client, b["id"], status)
    assert again["started_at"] == b["started_at"]
    assert again["finished_at"] == b["finished_at"]


def test_create_finished(make_book):
    b = make_book(status="finished").json()
    assert b["status"] == "finished"
    assert b["finished_at"] is not None and b["started_at"] is None


def test_create_reading(make_book):
    b = make_book(status="reading").json()
    assert b["started_at"] is not None and b["finished_at"] is None


def test_updated_at_changes(client, make_book):
    b = make_book().json()
    after = patch(client, b["id"], "reading")
    assert after["updated_at"] > b["updated_at"]
    assert after["created_at"] == b["created_at"]


def test_create_timestamps_one_clock(make_book):
    # §3: on create, created_at/updated_at and any status date come from one clock reading
    for status, field in (("reading", "started_at"), ("finished", "finished_at")):
        b = make_book(status=status).json()
        assert b[field] == b["created_at"] == b["updated_at"], b
