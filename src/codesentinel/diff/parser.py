"""Stage 3: parse a unified git diff into structured objects."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Hunk:
    old_start: int
    new_start: int
    lines: list[str] = field(default_factory=list)  # raw diff lines incl. +/-/ prefix

    @property
    def added(self) -> list[str]:
        return [line[1:] for line in self.lines if line.startswith("+")]

    @property
    def removed(self) -> list[str]:
        return [line[1:] for line in self.lines if line.startswith("-")]


@dataclass
class FileDiff:
    path: str          # new path (b/... side)
    old_path: str      # old path (a/... side), same as path for non-renames
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def added_lines(self) -> list[str]:
        return [line for h in self.hunks for line in h.added]

    @property
    def patch(self) -> str:
        """Reconstruct a minimal patch string for this file."""
        return "\n".join(line for h in self.hunks for line in h.lines)


_DIFF_HEADER = re.compile(r"^diff --git a/(.+?) b/(.+)$")
_HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def parse_diff(raw: str) -> list[FileDiff]:
    """Parse a unified diff string and return one FileDiff per changed file."""
    files: list[FileDiff] = []
    current_file: FileDiff | None = None
    current_hunk: Hunk | None = None

    for line in raw.splitlines():
        m = _DIFF_HEADER.match(line)
        if m:
            if current_hunk and current_file:
                current_file.hunks.append(current_hunk)
                current_hunk = None
            current_file = FileDiff(path=m.group(2), old_path=m.group(1))
            files.append(current_file)
            continue

        if current_file is None:
            continue

        m = _HUNK_HEADER.match(line)
        if m:
            if current_hunk:
                current_file.hunks.append(current_hunk)
            current_hunk = Hunk(old_start=int(m.group(1)), new_start=int(m.group(2)))
            continue

        if current_hunk is not None and (line.startswith(("+", "-", " "))):
            current_hunk.lines.append(line)

    if current_hunk and current_file:
        current_file.hunks.append(current_hunk)

    return files
