"""Shared data models for the multi-agent review pipeline."""

from __future__ import annotations

from typing import Annotated, Any
from typing_extensions import TypedDict

from pydantic import BaseModel, field_validator

_SEVERITIES = {"critical", "high", "medium", "low", "info"}
_CATEGORIES = {"bug", "security", "maintainability", "test-gap"}


class Finding(BaseModel):
    file: str
    line: int = 0
    severity: str = "info"
    category: str
    title: str
    detail: str

    @field_validator("severity")
    @classmethod
    def _check_severity(cls, v: str) -> str:
        v = v.lower()
        return v if v in _SEVERITIES else "info"

    @field_validator("category")
    @classmethod
    def _check_category(cls, v: str) -> str:
        v = v.lower()
        return v if v in _CATEGORIES else "maintainability"

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


# ── LangGraph state ────────────────────────────────────────────────────────────
# Each specialist appends its findings; the critic reads all of them.

def _merge_lists(a: list, b: list) -> list:  # reducer for parallel fan-in
    return a + b


class ReviewState(TypedDict):
    patch: str                          # full patch text for this file
    context: str                        # retrieved repo context
    file_path: str
    bug_findings:             Annotated[list[dict], _merge_lists]
    security_findings:        Annotated[list[dict], _merge_lists]
    maintainability_findings: Annotated[list[dict], _merge_lists]
    test_gap_findings:        Annotated[list[dict], _merge_lists]
    final_findings:           Annotated[list[dict], _merge_lists]
