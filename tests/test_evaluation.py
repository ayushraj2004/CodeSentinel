"""Tests for codesentinel.evaluation."""

import pytest
from codesentinel.evaluation.bugs import load_catalogue, inject, make_diff, BugSpec
from codesentinel.evaluation.metrics import BugResult, EvalReport, MetricSet, compare_models
from codesentinel.diff import parse_diff


# ── Catalogue ──────────────────────────────────────────────────────────────────

def test_catalogue_loads():
    specs = load_catalogue()
    assert len(specs) >= 8


def test_catalogue_has_required_fields():
    for spec in load_catalogue():
        assert spec.id
        assert spec.category in {"bug", "security", "maintainability", "test-gap"}
        assert spec.severity in {"critical", "high", "medium", "low", "info"}


# ── Injection ──────────────────────────────────────────────────────────────────

def test_inject_replaces_original():
    spec = BugSpec(
        id="test", category="bug", severity="high",
        description="d", original="return a / b", injected="return a / 0", hint="zero",
    )
    result = inject("def f():\n    return a / b\n", spec)
    assert "return a / 0" in result
    assert "return a / b" not in result


def test_inject_appends_when_original_empty():
    spec = BugSpec(
        id="test", category="test-gap", severity="low",
        description="d", original="", injected="def new_fn(): pass", hint="new_fn",
    )
    result = inject("existing code\n", spec)
    assert "def new_fn(): pass" in result
    assert "existing code" in result


def test_inject_no_match_appends():
    spec = BugSpec(
        id="test", category="bug", severity="low",
        description="d", original="NOT_IN_SOURCE", injected="injected", hint="x",
    )
    result = inject("source code\n", spec)
    assert "injected" in result


# ── make_diff ──────────────────────────────────────────────────────────────────

def test_make_diff_produces_valid_diff():
    diff = make_diff("old\n", "new\n", "f.py")
    assert "diff --git" in diff
    assert "-old" in diff
    assert "+new" in diff


def test_make_diff_is_parseable():
    diff = make_diff("a = 1\n", "a = 2\n", "x.py")
    files = parse_diff(diff)
    assert len(files) == 1
    assert files[0].path == "x.py"


def test_make_diff_identical_returns_empty():
    assert make_diff("same\n", "same\n") == ""


# ── MetricSet ──────────────────────────────────────────────────────────────────

def test_metric_set_perfect():
    m = MetricSet(tp=5, fp=0, fn=0)
    assert m.precision == 1.0
    assert m.recall == 1.0
    assert m.f1 == 1.0


def test_metric_set_zero_division():
    m = MetricSet(tp=0, fp=0, fn=0)
    assert m.precision == 0.0
    assert m.recall == 0.0
    assert m.f1 == 0.0


def test_metric_set_partial():
    m = MetricSet(tp=2, fp=1, fn=1)
    assert round(m.precision, 3) == round(2 / 3, 3)
    assert round(m.recall, 3) == round(2 / 3, 3)  # recall = tp/(tp+fn) = 2/3


# ── EvalReport ─────────────────────────────────────────────────────────────────

def _make_report(model="m", detected_flags=None):
    specs = load_catalogue()
    flags = detected_flags or [True] * len(specs)
    report = EvalReport(model=model)
    for spec, detected in zip(specs, flags):
        report.results.append(
            BugResult(spec.id, spec.category, spec.severity, spec.hint, [], detected=detected)
        )
    report.compute()
    return report


def test_eval_report_all_detected():
    report = _make_report(detected_flags=[True] * 8)
    assert report.overall.tp == 8
    assert report.overall.fn == 0
    assert report.overall.recall == 1.0


def test_eval_report_none_detected():
    report = _make_report(detected_flags=[False] * 8)
    assert report.overall.tp == 0
    assert report.overall.fn == 8
    assert report.overall.recall == 0.0


def test_eval_report_by_category_populated():
    report = _make_report()
    assert "bug" in report.by_category
    assert "security" in report.by_category


def test_eval_report_summary_keys():
    report = _make_report()
    s = report.summary()
    assert "model" in s
    assert "overall" in s
    assert "by_category" in s
    assert "by_severity" in s


# ── compare_models ─────────────────────────────────────────────────────────────

def test_compare_models_sorted_by_f1():
    good = _make_report("good", [True] * 8)
    bad = _make_report("bad", [False] * 8)
    table = compare_models([bad, good])
    assert table[0]["model"] == "good"


def test_compare_models_single():
    report = _make_report("only")
    table = compare_models([report])
    assert len(table) == 1
