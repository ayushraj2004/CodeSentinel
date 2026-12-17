"""Bug injection: load the catalogue and produce synthetic diffs for evaluation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

_DEFAULT_CATALOGUE = Path(__file__).parent.parent.parent.parent / "data" / "eval_bugs.json"


@dataclass
class BugSpec:
    id: str
    category: str
    severity: str
    description: str
    original: str       # text to replace (empty → pure addition)
    injected: str       # replacement / addition
    hint: str           # keyword the model should mention


def load_catalogue(path: Path | None = None) -> list[BugSpec]:
    p = path or _DEFAULT_CATALOGUE
    raw = json.loads(p.read_text(encoding="utf-8"))
    return [BugSpec(**item) for item in raw]


def inject(source: str, spec: BugSpec) -> str:
    """Return *source* with *spec* injected.  Pure additions are appended."""
    if spec.original and spec.original in source:
        return source.replace(spec.original, spec.injected, 1)
    return source + "\n" + spec.injected


def make_diff(original: str, modified: str, filename: str = "target.py") -> str:
    """Produce a minimal unified diff string (no external tools needed)."""
    orig_lines = original.splitlines(keepends=True)
    mod_lines = modified.splitlines(keepends=True)

    import difflib
    udiff = list(
        difflib.unified_diff(
            orig_lines, mod_lines,
            fromfile=f"a/{filename}",
            tofile=f"b/{filename}",
        )
    )
    if not udiff:
        return ""

    header = f"diff --git a/{filename} b/{filename}\n"
    return header + "".join(udiff)
