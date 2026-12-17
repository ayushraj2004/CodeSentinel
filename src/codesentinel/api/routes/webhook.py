"""POST /webhook/github — receives GitHub pull_request events."""

from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status

from codesentinel.config import Settings, get_settings
from codesentinel.integrations.queue import queue

log = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["webhook"])


def _verify_signature(secret: str, body: bytes, sig_header: str) -> None:
    if not secret:
        return  # signature checking disabled when no secret configured
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig_header):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")


async def _run_review(
    review_id: str, owner: str, repo: str, pr_number: int, settings: Settings
) -> None:
    """Background task: fetch diff → run agents → store findings."""
    try:
        from codesentinel.agents import review_diff
        from codesentinel.diff import parse_diff
        from codesentinel.integrations.github import (
            fetch_pr_diff,
            get_pr_head_sha,
            post_review,
        )

        raw_diff = fetch_pr_diff(owner, repo, pr_number, settings)
        file_diffs = parse_diff(raw_diff)
        findings = review_diff(file_diffs, settings)
        queue.set_findings(review_id, findings)
        log.info("Review %s complete: %d finding(s)", review_id, len(findings))

        if not settings.approval_required:
            review = queue.decide(review_id, approved=True)
            if review:
                commit_sha = get_pr_head_sha(owner, repo, pr_number, settings)
                post_review(
                    owner, repo, pr_number, commit_sha,
                    findings, approved=True, settings=settings,
                )
    except Exception as exc:  # noqa: BLE001
        log.error("Background review %s failed: %s", review_id, exc)


@router.post("/github", status_code=status.HTTP_202_ACCEPTED)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
    x_hub_signature_256: Annotated[str, Header()] = "",
    x_github_event: Annotated[str, Header()] = "",
) -> dict[str, Any]:
    body = await request.body()
    _verify_signature(settings.github_webhook_secret, body, x_hub_signature_256)

    if x_github_event != "pull_request":
        return {"accepted": False, "reason": "event ignored"}

    payload = await request.json()
    action = payload.get("action", "")
    if action not in {"opened", "synchronize", "reopened"}:
        return {"accepted": False, "reason": f"action {action!r} ignored"}

    pr = payload["pull_request"]
    owner = payload["repository"]["owner"]["login"]
    repo = payload["repository"]["name"]
    pr_number = pr["number"]
    commit_sha = pr["head"]["sha"]

    review = queue.enqueue(owner, repo, pr_number, commit_sha)
    background_tasks.add_task(_run_review, review.id, owner, repo, pr_number, settings)
    log.info("Enqueued review %s for %s/%s#%d", review.id, owner, repo, pr_number)
    return {"accepted": True, "review_id": review.id}
