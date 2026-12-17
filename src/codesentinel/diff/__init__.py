"""Diff parsing (Stage 3): turn a git diff into files, hunks and line numbers."""

from codesentinel.diff.parser import FileDiff, Hunk, parse_diff

__all__ = ["parse_diff", "FileDiff", "Hunk"]
