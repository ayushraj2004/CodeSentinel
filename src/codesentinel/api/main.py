"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from codesentinel import __version__
from codesentinel.api.routes import health, reviews, stats, webhook
from codesentinel.config import get_settings
from codesentinel.logging_setup import configure_logging

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build the FastAPI app. Run with: ``uvicorn codesentinel.api.main:create_app --factory``."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="CodeSentinel",
        version=__version__,
        description="Local-first, multi-agent AI code reviewer for GitHub pull requests.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:4173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(webhook.router)
    app.include_router(reviews.router)
    app.include_router(stats.router)

    logger.info("CodeSentinel %s ready (LLM=%s)", __version__, settings.llm_model)
    return app
