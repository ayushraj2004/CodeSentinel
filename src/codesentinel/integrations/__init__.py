"""External integrations (Stage 5): GitHub webhooks and PR comment posting."""

from codesentinel.integrations.github import fetch_pr_diff, get_pr_head_sha, post_review
from codesentinel.integrations.queue import ApprovalQueue, QueuedReview, ReviewStatus, queue

__all__ = [
    "fetch_pr_diff", "post_review", "get_pr_head_sha",
    "ApprovalQueue", "QueuedReview", "ReviewStatus", "queue",
]
