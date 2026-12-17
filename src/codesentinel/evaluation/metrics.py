"""Evaluation metrics: precision, recall, F1 and model comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BugResult:
    bug_id: str
    category: str
    severity: str
    hint: str
    findings: list[dict[str, Any]]   # raw findings returned by the pipeline
    detected: bool = False           # True if any finding matches the hint


@dataclass
class MetricSet:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0


@dataclass
class EvalReport:
    model: str
    results: list[BugResult] = field(default_factory=list)

    # aggregated
    overall: MetricSet = field(default_factory=MetricSet)
    by_category: dict[str, MetricSet] = field(default_factory=dict)
    by_severity: dict[str, MetricSet] = field(default_factory=dict)

    def compute(self) -> None:
        """Populate overall / by_category / by_severity from self.results."""
        self.overall = MetricSet()
        self.by_category = {}
        self.by_severity = {}

        for r in self.results:
            cat = r.category
            sev = r.severity
            self.by_category.setdefault(cat, MetricSet())
            self.by_severity.setdefault(sev, MetricSet())

            if r.detected:
                self.overall.tp += 1
                self.by_category[cat].tp += 1
                self.by_severity[sev].tp += 1
                # count extra findings beyond the injected bug as FP
                extra_fp = max(0, len(r.findings) - 1)
                self.overall.fp += extra_fp
                self.by_category[cat].fp += extra_fp
            else:
                self.overall.fn += 1
                self.by_category[cat].fn += 1
                self.by_severity[sev].fn += 1
                self.overall.fp += len(r.findings)
                self.by_category[cat].fp += len(r.findings)

    def summary(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "overall": {
                "precision": round(self.overall.precision, 3),
                "recall": round(self.overall.recall, 3),
                "f1": round(self.overall.f1, 3),
                "tp": self.overall.tp,
                "fp": self.overall.fp,
                "fn": self.overall.fn,
            },
            "by_category": {
                k: {
                    "precision": round(v.precision, 3),
                    "recall": round(v.recall, 3),
                    "f1": round(v.f1, 3),
                }
                for k, v in self.by_category.items()
            },
            "by_severity": {
                k: {
                    "precision": round(v.precision, 3),
                    "recall": round(v.recall, 3),
                    "f1": round(v.f1, 3),
                }
                for k, v in self.by_severity.items()
            },
        }


def compare_models(reports: list[EvalReport]) -> list[dict[str, Any]]:
    """Return a sorted comparison table (best F1 first)."""
    rows = [r.summary() for r in reports]
    return sorted(rows, key=lambda x: x["overall"]["f1"], reverse=True)
