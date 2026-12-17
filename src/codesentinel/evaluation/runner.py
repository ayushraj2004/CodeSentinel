"""Evaluation runner: inject bugs → review → score."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from codesentinel.agents import review_diff
from codesentinel.config import Settings
from codesentinel.diff import parse_diff
from codesentinel.evaluation.bugs import BugSpec, inject, load_catalogue, make_diff
from codesentinel.evaluation.metrics import BugResult, EvalReport

log = logging.getLogger(__name__)

# Minimal Python source used as the injection target when no real file is given.
_STUB_SOURCE = '''\
import os
import logging

log = logging.getLogger(__name__)


def divide(a, b):
    return a / b


def get_user(user):
    if user is not None:
        return user.name


def fetch(cursor, user_id):
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))


def read_file(BASE_DIR, name):
    path = BASE_DIR / name
    return path.read_text()


def safe_filename(name):
    return name.replace("..", "").strip("/")


def process(items, n):
    return items[0:n]


def store(api_key=None):
    api_key = os.environ["API_KEY"]


def run():
    try:
        divide(1, 0)
    except ValueError as e:
        log.error(e)
'''


def _detection_hit(findings: list[dict[str, Any]], spec: BugSpec) -> bool:
    """Return True if any finding mentions the bug's hint keyword."""
    hint = spec.hint.lower()
    for f in findings:
        text = (
            str(f.get("title", "")) + " " +
            str(f.get("detail", "")) + " " +
            str(f.get("category", ""))
        ).lower()
        if hint in text or spec.category in text:
            return True
    return False


def run_evaluation(
    settings: Settings,
    catalogue_path: Path | None = None,
    source: str = _STUB_SOURCE,
    filename: str = "target.py",
) -> EvalReport:
    """Run every bug in the catalogue through the review pipeline and return a report."""
    specs = load_catalogue(catalogue_path)
    report = EvalReport(model=settings.llm_model)

    for spec in specs:
        log.info("Evaluating bug %r …", spec.id)
        modified = inject(source, spec)
        raw_diff = make_diff(source, modified, filename)

        if not raw_diff:
            log.warning("Bug %r produced no diff — skipping", spec.id)
            continue

        file_diffs = parse_diff(raw_diff)
        try:
            findings = review_diff(file_diffs, settings)
        except Exception as exc:  # noqa: BLE001
            log.error("Review failed for bug %r: %s", spec.id, exc)
            findings = []

        detected = _detection_hit(findings, spec)
        report.results.append(
            BugResult(
                bug_id=spec.id,
                category=spec.category,
                severity=spec.severity,
                hint=spec.hint,
                findings=findings,
                detected=detected,
            )
        )
        log.info("  %s detected=%s findings=%d", spec.id, detected, len(findings))

    report.compute()
    return report
