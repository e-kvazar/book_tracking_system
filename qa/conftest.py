import os
import uuid

import httpx
import pytest

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000").rstrip("/") + "/api/v1"


@pytest.fixture
def client():
    with httpx.Client(base_url=BASE_URL, timeout=10) as c:
        yield c


@pytest.fixture
def make_book(client):
    """Create books with unique titles; delete everything created at teardown."""
    created = []

    def _make(title=None, author="QA Author", **extra):
        title = title or f"QA {uuid.uuid4().hex[:8]}"
        r = client.post("/books", json={"title": title, "author": author, **extra})
        if r.status_code == 201:
            created.append(r.json()["id"])
        return r

    yield _make
    for book_id in created:
        client.delete(f"/books/{book_id}")


def uniq(prefix="QA"):
    return f"{prefix} {uuid.uuid4().hex[:8]}"
