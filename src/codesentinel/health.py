"""Health checks for the services CodeSentinel depends on (Ollama and Qdrant).

The same functions power both the ``codesentinel doctor`` CLI command and the
``/ready`` API endpoint, so there is a single source of truth for "is the
environment ready?".
"""

from __future__ import annotations

import httpx
from pydantic import BaseModel

from codesentinel.config import Settings


class ComponentStatus(BaseModel):
    """Result of checking one component."""

    name: str
    ok: bool
    detail: str


class HealthReport(BaseModel):
    """Aggregated result of all checks. ``ok`` is True only if every component is ok."""

    ok: bool
    components: list[ComponentStatus]


def model_is_installed(wanted: str, installed: list[str]) -> bool:
    """Return True if ``wanted`` is among Ollama's installed model names.

    Ollama lists models with an explicit tag (``nomic-embed-text:latest``). A name
    configured without a tag therefore means ``:latest``.
    """
    wanted = wanted.strip()
    candidates = {wanted} if ":" in wanted else {wanted, f"{wanted}:latest"}
    return any(name in candidates for name in installed)


def check_ollama(settings: Settings, client: httpx.Client | None = None) -> list[ComponentStatus]:
    """Check that Ollama is reachable and that the LLM and embedding models are pulled."""
    base = settings.ollama_base_url
    getter = client or httpx
    try:
        response = getter.get(f"{base}/api/tags", timeout=settings.health_check_timeout)
        response.raise_for_status()
        installed = [m["name"] for m in response.json().get("models", [])]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        return [
            ComponentStatus(
                name="ollama",
                ok=False,
                detail=f"Cannot reach Ollama at {base} ({type(exc).__name__}). Is it running?",
            )
        ]

    results = [
        ComponentStatus(
            name="ollama",
            ok=True,
            detail=f"Reachable at {base} ({len(installed)} models installed)",
        )
    ]
    for label, model in (("llm_model", settings.llm_model), ("embed_model", settings.embed_model)):
        if model_is_installed(model, installed):
            results.append(ComponentStatus(name=label, ok=True, detail=f"{model} is available"))
        else:
            results.append(
                ComponentStatus(
                    name=label,
                    ok=False,
                    detail=f"{model} is not installed. Run: ollama pull {model}",
                )
            )
    return results


def check_qdrant(settings: Settings, client: httpx.Client | None = None) -> ComponentStatus:
    """Check that the Qdrant vector database answers its health endpoint."""
    base = settings.qdrant_url
    getter = client or httpx
    try:
        response = getter.get(f"{base}/healthz", timeout=settings.health_check_timeout)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        return ComponentStatus(
            name="qdrant",
            ok=False,
            detail=f"Cannot reach Qdrant at {base} ({type(exc).__name__}). Is it running?",
        )
    return ComponentStatus(name="qdrant", ok=True, detail=f"Reachable at {base}")


def run_all_checks(settings: Settings, client: httpx.Client | None = None) -> HealthReport:
    """Run every check and combine the results into one report."""
    components = [*check_ollama(settings, client), check_qdrant(settings, client)]
    return HealthReport(ok=all(c.ok for c in components), components=components)
