"""Liveness and readiness endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from codesentinel import __version__
from codesentinel.config import Settings, get_settings
from codesentinel.health import HealthReport, run_all_checks

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    """Liveness probe: the API process is up. Does not touch Ollama or Qdrant."""
    return {"status": "ok", "version": __version__}


@router.get("/ready", response_model=HealthReport)
def readiness(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthReport:
    """Readiness probe: Ollama, both models and Qdrant are all available.

    Returns HTTP 503 (with the same detailed report) if anything is missing.
    """
    report = run_all_checks(settings)
    if not report.ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
