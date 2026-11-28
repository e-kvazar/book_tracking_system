"""§4 503 behaviour. Needs postgres stopped: run with QA_DB_DOWN=1 after `docker compose stop postgres`."""
import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("QA_DB_DOWN") != "1", reason="needs postgres stopped (QA_DB_DOWN=1)")

DOWN = {"detail": "Database unavailable."}


def test_db_endpoints_503(client):
    bid = uuid.uuid4()
    calls = [
        ("GET", "/books", None),
        ("GET", "/books?status=reading", None),
        ("POST", "/books", {"title": "QA down", "author": "A"}),
        ("PATCH", f"/books/{bid}", {"status": "reading"}),
        ("DELETE", f"/books/{bid}", None),
        ("GET", "/health/ready", None),
    ]
    for method, path, body in calls:
        r = client.request(method, path, json=body)
        assert r.status_code == 503, (method, path, r.status_code, r.text)
        assert r.json() == DOWN, (method, path, r.text)


def test_liveness_and_validation_unaffected(client):
    assert client.get("/health").status_code == 200
    # validation happens before the DB is touched
    assert client.post("/books", json={"title": "   ", "author": "A"}).status_code == 422
