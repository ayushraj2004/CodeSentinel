"""Tests for codesentinel.agents."""

import json
from unittest.mock import MagicMock, patch

import pytest

from codesentinel.agents.graph import _parse, build_graph
from codesentinel.agents.models import Finding
from codesentinel.agents.reviewer import review_diff
from codesentinel.config import Settings
from codesentinel.diff import parse_diff

# ── Finding model ──────────────────────────────────────────────────────────────

def test_finding_normalises_severity():
    f = Finding(file="a.py", severity="HIGH", category="bug", title="t", detail="d")
    assert f.severity == "high"


def test_finding_normalises_category():
    f = Finding(file="a.py", severity="info", category="BUG", title="t", detail="d")
    assert f.category == "bug"


def test_finding_invalid_severity_falls_back_to_info():
    f = Finding(file="a.py", severity="extreme", category="bug", title="t", detail="d")
    assert f.severity == "info"


def test_finding_invalid_category_falls_back_to_maintainability():
    f = Finding(file="a.py", severity="low", category="unknown", title="t", detail="d")
    assert f.category == "maintainability"


def test_finding_to_dict():
    f = Finding(file="a.py", line=5, severity="high", category="security", title="t", detail="d")
    d = f.to_dict()
    assert d["file"] == "a.py"
    assert d["line"] == 5


# ── Graph compilation ──────────────────────────────────────────────────────────

def test_graph_has_expected_nodes():
    g = build_graph()
    assert set(g.nodes) == {"bug_agent", "sec_agent", "maint_agent", "test_agent", "critic"}


def test_graph_compiles_without_error():
    compiled = build_graph().compile()
    assert compiled is not None


# ── _parse helper ──────────────────────────────────────────────────────────────

def test_parse_valid_json_array():
    raw = '[{"file":"a.py","line":1,"severity":"high","category":"bug","title":"t","detail":"d"}]'
    results = _parse(raw, "a.py", "bug")
    assert len(results) == 1
    assert results[0]["severity"] == "high"


def test_parse_json_in_markdown_fence():
    raw = (
        '```json\n'
        '[{"file":"a.py","line":1,"severity":"low","category":"bug","title":"t","detail":"d"}]'
        '\n```'
    )
    results = _parse(raw, "a.py", "bug")
    assert len(results) == 1


def test_parse_empty_array():
    assert _parse("[]", "a.py", "bug") == []


def test_parse_no_json_returns_empty():
    assert _parse("Sorry, I cannot help with that.", "a.py", "bug") == []


def test_parse_sets_default_file():
    raw = '[{"line":1,"severity":"low","category":"bug","title":"t","detail":"d"}]'
    results = _parse(raw, "default.py", "bug")
    assert results[0]["file"] == "default.py"


# ── review_diff with mocked LLM ───────────────────────────────────────────────

_FAKE_FINDING = json.dumps([{
    "file": "foo.py", "line": 3, "severity": "high",
    "category": "bug", "title": "Division by zero", "detail": "Add a guard."
}])


@pytest.fixture
def settings():
    return Settings()


def test_review_diff_returns_findings(settings):
    diff = """\
diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1 +1 @@
-    pass
+    return a / b
"""
    file_diffs = parse_diff(diff)

    mock_resp = MagicMock()
    mock_resp.content = _FAKE_FINDING

    with patch("codesentinel.agents.graph._make_llm") as mock_llm_factory, \
         patch("codesentinel.agents.reviewer._retrieve_context", return_value=""):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = mock_resp
        mock_llm_factory.return_value = mock_llm

        findings = review_diff(file_diffs, settings)

    assert len(findings) > 0
    assert any(f.get("category") == "bug" for f in findings)


def test_review_diff_empty_diff_returns_empty(settings):
    assert review_diff([], settings) == []


def test_review_diff_skips_files_with_no_hunks(settings):
    file_diffs = parse_diff("diff --git a/x.py b/x.py\n")
    with patch("codesentinel.agents.reviewer._retrieve_context", return_value=""):
        result = review_diff(file_diffs, settings)
    assert result == []
