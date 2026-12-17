"""GitHub REST API client for fetching diffs and posting PR review comments."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from codesentinel.config import Settings

log = logging.getLogger(__name__)

_BASE = "https://api.github.com"


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def fetch_pr_diff(owner: str, repo: str, pr_number: int, settings: Settings) -> str:
    """Return the unified diff for a pull request."""
    url = f"{_BASE}/repos/{owner}/{repo}/pulls/{pr_number}"
    with httpx.Client(timeout=30) as client:
        resp = client.get(
            url,
            headers={**_headers(settings.github_token), "Accept": "application/vnd.github.diff"},
        )
        resp.raise_for_status()
        return resp.text


def get_pr_head_sha(owner: str, repo: str, pr_number: int, settings: Settings) -> str:
    """Return the HEAD commit SHA of a pull request."""
    url = f"{_BASE}/repos/{owner}/{repo}/pulls/{pr_number}"
    with httpx.Client(timeout=15) as client:
        resp = client.get(url, headers=_headers(settings.github_token))
        resp.raise_for_status()
        return resp.json()["head"]["sha"]


def post_review(
    owner: str,
    repo: str,
    pr_number: int,
    commit_sha: str,
    findings: list[dict[str, Any]],
    approved: bool,
    settings: Settings,
) -> None:
    """Submit a pull-request review with inline comments for each finding."""
    comments = []
    for f in findings:
        if not f.get("file") or not f.get("line"):
            continue
        severity = f.get("severity", "info").upper()
        body = f"**[{severity}] {f.get('title', '')}**\n\n{f.get('detail', '')}"
        comments.append({
            "path": f["file"],
            "line": f["line"],
            "side": "RIGHT",
            "body": body,
        })

    event = "APPROVE" if approved else "REQUEST_CHANGES"
    summary_lines = [
        f"- [{f.get('severity', '?').upper()}] "
        f"`{f.get('file', '')}:{f.get('line', 0)}` — {f.get('title', '')}"
        for f in findings
    ]
    body = "## CodeSentinel Review\n\n" + (
        "\n".join(summary_lines) if summary_lines else "No issues found. ✅"
    )

    payload: dict[str, Any] = {
        "commit_id": commit_sha,
        "body": body,
        "event": event,
        "comments": comments,
    }

    url = f"{_BASE}/repos/{owner}/{repo}/pulls/{pr_number}/reviews"
    with httpx.Client(timeout=30) as client:
        resp = client.post(url, headers=_headers(settings.github_token), json=payload)
        resp.raise_for_status()
    log.info(
        "Posted review to %s/%s#%d (%s, %d comments)",
        owner, repo, pr_number, event, len(comments),
    )
