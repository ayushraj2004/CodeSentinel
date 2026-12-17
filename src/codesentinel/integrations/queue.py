"""In-memory approval queue for PR reviews.

Each entry moves through:  pending → approved | rejected
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class QueuedReview(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    owner: str
    repo: str
    pr_number: int
    commit_sha: str
    findings: list[dict[str, Any]] = []
    status: ReviewStatus = ReviewStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    decided_at: datetime | None = None


class ApprovalQueue:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, QueuedReview] = {}

    def enqueue(self, owner: str, repo: str, pr_number: int, commit_sha: str) -> QueuedReview:
        review = QueuedReview(owner=owner, repo=repo, pr_number=pr_number, commit_sha=commit_sha)
        with self._lock:
            self._store[review.id] = review
        return review

    def set_findings(self, review_id: str, findings: list[dict[str, Any]]) -> None:
        with self._lock:
            if review_id in self._store:
                self._store[review_id].findings = findings

    def get(self, review_id: str) -> QueuedReview | None:
        with self._lock:
            return self._store.get(review_id)

    def list_all(self) -> list[QueuedReview]:
        with self._lock:
            return list(self._store.values())

    def decide(self, review_id: str, approved: bool) -> QueuedReview | None:
        with self._lock:
            review = self._store.get(review_id)
            if review is None or review.status != ReviewStatus.PENDING:
                return None
            review.status = ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED
            review.decided_at = datetime.now(timezone.utc)
            return review


# Module-level singleton shared across the FastAPI app
queue = ApprovalQueue()
