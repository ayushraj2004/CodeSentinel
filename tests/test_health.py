import httpx
import pytest
from fastapi.testclient import TestClient

from codesentinel.api.main import create_app
from codesentinel.config import Settings
from codesentinel.health import (
    ComponentStatus,
    HealthReport,
    check_ollama,
    check_qdrant,
    model_is_installed,
    run_all_checks,
)


def make_client(handler) -> httpx.Client:
    """An httpx client that answers from ``handler`` instead of the network."""
    return httpx.Client(transport=httpx.MockTransport(handler))


def healthy_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/tags":
        return httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5-coder:3b"}, {"name": "nomic-embed-text:latest"}]},
        )
    if request.url.path == "/healthz":
        return httpx.Response(200, text="healthz check passed")
    return httpx.Response(404)


def unreachable_handler(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("connection refused", request=request)


# --- model_is_installed -------------------------------------------------------


@pytest.mark.parametrize(
    ("wanted", "installed", "expected"),
    [
        ("qwen2.5-coder:3b", ["qwen2.5-coder:3b"], True),
        ("qwen2.5-coder:7b", ["qwen2.5-coder:3b"], False),
        ("nomic-embed-text", ["nomic-embed-text:latest"], True),
        ("nomic-embed-text:latest", ["nomic-embed-text:latest"], True),
        ("nomic-embed-text", [], False),
        ("qwen2.5-coder", ["qwen2.5-coder:3b"], False),  # untagged means :latest only
    ],
)
def test_model_is_installed(wanted, installed, expected):
    assert model_is_installed(wanted, installed) is expected


# --- check_ollama -------------------------------------------------------------


def test_check_ollama_all_good():
    results = check_ollama(Settings(), make_client(healthy_handler))
    assert [r.name for r in results] == ["ollama", "llm_model", "embed_model"]
    assert all(r.ok for r in results)


def test_check_ollama_reports_missing_model_with_fix():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "nomic-embed-text:latest"}]})

    results = {r.name: r for r in check_ollama(Settings(), make_client(handler))}
    assert results["ollama"].ok
    assert results["embed_model"].ok
    assert not results["llm_model"].ok
    assert "ollama pull qwen2.5-coder:3b" in results["llm_model"].detail


def test_check_ollama_unreachable():
    results = check_ollama(Settings(), make_client(unreachable_handler))
    assert len(results) == 1
    assert results[0].name == "ollama"
    assert not results[0].ok
    assert "ConnectError" in results[0].detail


def test_check_ollama_http_error_status():
    results = check_ollama(Settings(), make_client(lambda request: httpx.Response(500)))
    assert not results[0].ok


def test_check_ollama_garbage_response():
    client = make_client(lambda request: httpx.Response(200, text="<html>"))
    results = check_ollama(Settings(), client)
    assert not results[0].ok


# --- check_qdrant -------------------------------------------------------------


def test_check_qdrant_ok():
    assert check_qdrant(Settings(), make_client(healthy_handler)).ok


def test_check_qdrant_unreachable():
    status = check_qdrant(Settings(), make_client(unreachable_handler))
    assert not status.ok
    assert "Qdrant" in status.detail


def test_check_qdrant_bad_status():
    assert not check_qdrant(Settings(), make_client(lambda request: httpx.Response(503))).ok


# --- run_all_checks -----------------------------------------------------------


def test_run_all_checks_healthy():
    report = run_all_checks(Settings(), make_client(healthy_handler))
    assert report.ok
    assert [c.name for c in report.components] == ["ollama", "llm_model", "embed_model", "qdrant"]


def test_run_all_checks_fails_if_any_component_fails():
    report = run_all_checks(Settings(), make_client(unreachable_handler))
    assert not report.ok
    assert {c.name for c in report.components} == {"ollama", "qdrant"}


# --- API endpoints ------------------------------------------------------------


@pytest.fixture
def api() -> TestClient:
    return TestClient(create_app())


def test_liveness(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_ok(api, monkeypatch):
    report = HealthReport(ok=True, components=[ComponentStatus(name="x", ok=True, detail="fine")])
    monkeypatch.setattr("codesentinel.api.routes.health.run_all_checks", lambda settings: report)
    response = api.get("/ready")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_readiness_returns_503_with_details_when_not_ready(api, monkeypatch):
    report = HealthReport(
        ok=False, components=[ComponentStatus(name="qdrant", ok=False, detail="down")]
    )
    monkeypatch.setattr("codesentinel.api.routes.health.run_all_checks", lambda settings: report)
    response = api.get("/ready")
    assert response.status_code == 503
    assert response.json()["components"][0]["name"] == "qdrant"
