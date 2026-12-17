"""Evaluation harness (Stage 7): bug injection, precision/recall, model comparison."""

from codesentinel.evaluation.bugs import BugSpec, inject, load_catalogue, make_diff
from codesentinel.evaluation.metrics import BugResult, EvalReport, MetricSet, compare_models
from codesentinel.evaluation.runner import run_evaluation

__all__ = [
    "BugSpec", "load_catalogue", "inject", "make_diff",
    "EvalReport", "BugResult", "MetricSet", "compare_models",
    "run_evaluation",
]
