"""Review queue REST endpoints.

GET  /reviews              – list all queued reviews
GET  /reviews/{id}         – get one review
POST /reviews/{id}/approve – approve and post to GitHub
POST /reviews/{id}/reject  – reject (no GitHub post)
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from codesentinel.config import Settings, get_settings
from codesentinel.integrations.queue import QueuedReview, ReviewStatus, queue

log = logging.getLogger(__name__)
router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("", response_model=list[QueuedReview])
def list_reviews() -> list[QueuedReview]:
    return queue.list_all()


@router.get("/{review_id}", response_model=QueuedReview)
def get_review(review_id: str) -> QueuedReview:
    review = queue.get(review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    return review


def _decide(review_id: str, approved: bool, settings: Settings) -> dict[str, Any]:
    review = queue.get(review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    if review.status != ReviewStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Review already {review.status}",
        )

    decided = queue.decide(review_id, approved)
    if decided is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Decision failed")

    if approved and settings.github_token:
        try:
            from codesentinel.integrations.github import post_review
            post_review(
                decided.owner, decided.repo, decided.pr_number,
                decided.commit_sha, decided.findings, approved=True,
                settings=settings,
            )
        except Exception as exc:  # noqa: BLE001
            log.error("Failed to post review to GitHub: %s", exc)

    return {"review_id": review_id, "status": decided.status}


@router.post("/{review_id}/approve")
def approve_review(
    review_id: str,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    return _decide(review_id, approved=True, settings=settings)


@router.post("/{review_id}/reject")
def reject_review(review_id: str) -> dict[str, Any]:
    return _decide(review_id, approved=False, settings=get_settings())
