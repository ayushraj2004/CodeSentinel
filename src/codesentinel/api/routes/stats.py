"""GET /stats — aggregated metrics for the dashboard."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from codesentinel.integrations.queue import ReviewStatus, queue

router = APIRouter(tags=["stats"])

_SEVERITY_WEIGHT = {"critical": 10, "high": 5, "medium": 2, "low": 1, "info": 0}


class SeverityCounts(BaseModel):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    info: int = 0


class StatsResponse(BaseModel):
    total_reviews: int
    pending: int
    approved: int
    rejected: int
    severity_counts: SeverityCounts
    health_score: float          # 0-100
    category_counts: dict[str, int]


@router.get("/stats", response_model=StatsResponse)
def get_stats() -> StatsResponse:
    reviews = queue.list_all()

    counts: dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    cat_counts: dict[str, int] = {"bug": 0, "security": 0, "maintainability": 0, "test-gap": 0}
    status_counts = {s: 0 for s in ReviewStatus}

    for r in reviews:
        status_counts[r.status] += 1
        for f in r.findings:
            sev = str(f.get("severity", "info")).lower()
            cat = str(f.get("category", "maintainability")).lower()
            counts[sev] = counts.get(sev, 0) + 1
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    # Health score: start at 100, subtract weighted penalty per finding
    total_findings = sum(counts.values())
    penalty = sum(_SEVERITY_WEIGHT.get(s, 0) * n for s, n in counts.items())
    health_score = max(0.0, 100.0 - penalty) if total_findings > 0 else 100.0

    return StatsResponse(
        total_reviews=len(reviews),
        pending=status_counts[ReviewStatus.PENDING],
        approved=status_counts[ReviewStatus.APPROVED],
        rejected=status_counts[ReviewStatus.REJECTED],
        severity_counts=SeverityCounts(**counts),
        health_score=round(health_score, 1),
        category_counts=cat_counts,
    )
