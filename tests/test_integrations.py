"""Tests for codesentinel.integrations.queue."""

import threading

import pytest

from codesentinel.integrations.queue import ApprovalQueue, ReviewStatus


@pytest.fixture
def q():
    return ApprovalQueue()


def test_enqueue_creates_pending_review(q):
    r = q.enqueue("owner", "repo", 1, "sha")
    assert r.status == ReviewStatus.PENDING
    assert r.owner == "owner"
    assert r.pr_number == 1


def test_get_returns_review(q):
    r = q.enqueue("o", "r", 2, "sha2")
    assert q.get(r.id) is r


def test_get_unknown_id_returns_none(q):
    assert q.get("nonexistent") is None


def test_list_all_returns_all(q):
    q.enqueue("o", "r", 1, "s1")
    q.enqueue("o", "r", 2, "s2")
    assert len(q.list_all()) == 2


def test_set_findings(q):
    r = q.enqueue("o", "r", 1, "sha")
    findings = [{"file": "a.py", "line": 1, "severity": "high",
                 "category": "bug", "title": "t", "detail": "d"}]
    q.set_findings(r.id, findings)
    assert q.get(r.id).findings == findings


def test_decide_approve(q):
    r = q.enqueue("o", "r", 1, "sha")
    decided = q.decide(r.id, approved=True)
    assert decided.status == ReviewStatus.APPROVED
    assert decided.decided_at is not None


def test_decide_reject(q):
    r = q.enqueue("o", "r", 1, "sha")
    decided = q.decide(r.id, approved=False)
    assert decided.status == ReviewStatus.REJECTED


def test_decide_twice_returns_none(q):
    r = q.enqueue("o", "r", 1, "sha")
    q.decide(r.id, approved=True)
    assert q.decide(r.id, approved=False) is None


def test_decide_unknown_id_returns_none(q):
    assert q.decide("bad-id", approved=True) is None


def test_concurrent_enqueue_is_safe(q):
    errors = []

    def worker():
        try:
            q.enqueue("o", "r", 1, "sha")
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(q.list_all()) == 50
