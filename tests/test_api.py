"""Integration tests against the FastAPI app via TestClient."""

import pytest
from fastapi.testclient import TestClient

from nostos.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def token(client):
    resp = client.post(
        "/api/auth/login",
        json={"username": "captain", "password": "test-password-123"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_login_bad_credentials(client):
    resp = client.post(
        "/api/auth/login", json={"username": "captain", "password": "wrong"}
    )
    assert resp.status_code == 401


def test_protected_route_requires_token(client):
    assert client.get("/api/chat/sessions").status_code == 401


def test_chat_session_lifecycle(client, token):
    h = {"X-Auth-Token": token}
    created = client.post("/api/chat/sessions", json={"title": "T1"}, headers=h)
    assert created.status_code == 200
    sid = created.json()["id"]

    listing = client.get("/api/chat/sessions", headers=h)
    assert any(s["id"] == sid for s in listing.json())

    deleted = client.delete(f"/api/chat/sessions/{sid}", headers=h)
    assert deleted.status_code == 200


def test_memory_remember_and_recall(client, token):
    h = {"X-Auth-Token": token}
    client.post("/api/memory", json={"text": "the lighthouse keeper waves north"}, headers=h)
    hits = client.get("/api/memory/recall", params={"q": "lighthouse"}, headers=h)
    assert hits.status_code == 200
    assert any("lighthouse" in m["text"] for m in hits.json())


def test_providers_listed(client, token):
    resp = client.get("/api/chat/providers", headers={"X-Auth-Token": token})
    assert "ollama" in resp.json()["all"]
