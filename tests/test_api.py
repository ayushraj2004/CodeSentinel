"""Tests for API routes: webhook, reviews, stats."""

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

import codesentinel.integrations.queue as queue_module  # noqa: F401
from codesentinel.api.main import create_app
from codesentinel.integrations.queue import ApprovalQueue, ReviewStatus


@pytest.fixture
def fresh_queue(monkeypatch):
    """Replace the module-level queue singleton with a fresh one per test."""
    q = ApprovalQueue()
    # patch the queue in every module that imports it directly
    import codesentinel.api.routes.reviews as reviews_mod
    import codesentinel.api.routes.stats as stats_mod
    import codesentinel.api.routes.webhook as webhook_mod
    monkeypatch.setattr(reviews_mod, "queue", q)
    monkeypatch.setattr(webhook_mod, "queue", q)
    monkeypatch.setattr(stats_mod, "queue", q)
    return q


@pytest.fixture
def client(fresh_queue):
    return TestClient(create_app())


# ── Webhook ────────────────────────────────────────────────────────────────────

def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _pr_payload(action="opened", pr_number=42):
    return {
        "action": action,
        "pull_request": {"number": pr_number, "head": {"sha": "abc123"}},
        "repository": {"owner": {"login": "owner"}, "name": "repo"},
    }


def test_webhook_accepts_pr_opened(client, fresh_queue, monkeypatch):
    monkeypatch.setattr("codesentinel.api.routes.webhook._run_review",
                        lambda *a, **kw: None)
    payload = json.dumps(_pr_payload()).encode()
    resp = client.post(
        "/webhook/github",
        content=payload,
        headers={"x-github-event": "pull_request", "content-type": "application/json"},
    )
    assert resp.status_code == 202
    assert resp.json()["accepted"] is True
    assert len(fresh_queue.list_all()) == 1


def test_webhook_ignores_non_pr_events(client):
    resp = client.post(
        "/webhook/github",
        json={"action": "created"},
        headers={"x-github-event": "push"},
    )
    assert resp.status_code == 202
    assert resp.json()["accepted"] is False


def test_webhook_ignores_closed_action(client, monkeypatch):
    monkeypatch.setattr("codesentinel.api.routes.webhook._run_review",
                        lambda *a, **kw: None)
    resp = client.post(
        "/webhook/github",
        json=_pr_payload(action="closed"),
        headers={"x-github-event": "pull_request"},
    )
    assert resp.json()["accepted"] is False


def test_webhook_rejects_bad_signature(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "mysecret")
    from codesentinel.config import get_settings
    get_settings.cache_clear()
    c = TestClient(create_app())
    resp = c.post(
        "/webhook/github",
        json=_pr_payload(),
        headers={"x-github-event": "pull_request", "x-hub-signature-256": "sha256=bad"},
    )
    assert resp.status_code == 401
    get_settings.cache_clear()


# ── Reviews ────────────────────────────────────────────────────────────────────

def test_list_reviews_empty(client):
    assert client.get("/reviews").json() == []


def test_get_review_not_found(client):
    assert client.get("/reviews/nonexistent").status_code == 404


def test_approve_review(client, fresh_queue, monkeypatch):
    r = fresh_queue.enqueue("o", "repo", 1, "sha")
    monkeypatch.setattr("codesentinel.api.routes.reviews._decide",
                        lambda rid, approved, settings: {"review_id": rid, "status": "approved"})
    resp = client.post(f"/reviews/{r.id}/approve")
    assert resp.status_code == 200


def test_reject_review(client, fresh_queue):
    r = fresh_queue.enqueue("o", "repo", 1, "sha")
    resp = client.post(f"/reviews/{r.id}/reject")
    assert resp.status_code == 200
    assert fresh_queue.get(r.id).status == ReviewStatus.REJECTED


def test_approve_already_decided_returns_409(client, fresh_queue):
    r = fresh_queue.enqueue("o", "repo", 1, "sha")
    fresh_queue.decide(r.id, approved=True)
    resp = client.post(f"/reviews/{r.id}/approve")
    assert resp.status_code == 409


# ── Stats ──────────────────────────────────────────────────────────────────────

def test_stats_empty_queue(client):
    resp = client.get("/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_reviews"] == 0
    assert data["health_score"] == 100.0


def test_stats_with_findings(client, fresh_queue):
    r = fresh_queue.enqueue("o", "repo", 1, "sha")
    fresh_queue.set_findings(r.id, [
        {"severity": "critical", "category": "security", "file": "a.py",
         "line": 1, "title": "t", "detail": "d"},
    ])
    data = client.get("/stats").json()
    assert data["severity_counts"]["critical"] == 1
    assert data["health_score"] < 100
    assert data["category_counts"]["security"] == 1
