"""Tests for codesentinel.diff.parser."""

import pytest
from codesentinel.diff import parse_diff, FileDiff, Hunk

_SIMPLE = """\
diff --git a/foo.py b/foo.py
--- a/foo.py
+++ b/foo.py
@@ -1,3 +1,4 @@
 def hello():
-    pass
+    return 42
+
"""

_MULTI_FILE = """\
diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1 +1 @@
-old_a
+new_a
diff --git a/b.py b/b.py
--- a/b.py
+++ b/b.py
@@ -1 +1 @@
-old_b
+new_b
"""

_MULTI_HUNK = """\
diff --git a/c.py b/c.py
--- a/c.py
+++ b/c.py
@@ -1,2 +1,2 @@
-line1
+LINE1
@@ -10,2 +10,2 @@
-line10
+LINE10
"""


def test_parse_simple_diff():
    files = parse_diff(_SIMPLE)
    assert len(files) == 1
    assert files[0].path == "foo.py"
    assert files[0].old_path == "foo.py"


def test_added_and_removed_lines():
    files = parse_diff(_SIMPLE)
    fd = files[0]
    assert "    return 42" in fd.added_lines
    assert "    pass" in [h for hunk in fd.hunks for h in hunk.removed]


def test_patch_property():
    files = parse_diff(_SIMPLE)
    patch = files[0].patch
    assert "-    pass" in patch
    assert "+    return 42" in patch


def test_multi_file_diff():
    files = parse_diff(_MULTI_FILE)
    assert len(files) == 2
    assert {f.path for f in files} == {"a.py", "b.py"}


def test_multi_hunk_diff():
    files = parse_diff(_MULTI_HUNK)
    assert len(files[0].hunks) == 2


def test_empty_diff_returns_empty_list():
    assert parse_diff("") == []


def test_diff_with_no_hunks_has_empty_added_lines():
    files = parse_diff("diff --git a/x.py b/x.py\n")
    assert files[0].added_lines == []


def test_hunk_start_lines():
    files = parse_diff(_MULTI_HUNK)
    hunks = files[0].hunks
    assert hunks[0].new_start == 1
    assert hunks[1].new_start == 10
