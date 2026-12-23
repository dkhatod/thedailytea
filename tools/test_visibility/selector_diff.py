"""What changed between two git revisions, as files and changed line ranges.

Split from ``selector.py``: that module decides *what to run*, and the honest
seam under it was "what changed" -- one bounded `git diff` read with its own
fail-soft contract (a bad ref, a missing git, a diff that cannot be read all
end in "no changes", never in a crash), which the selection code only
consumes. Nothing here knows about tests, coverage or the lake.

Ranges come from ``-U0`` hunks; a changed file with no hunks (binary, a
rename, a mode change) is file-level, i.e. its range list is empty and the
caller treats every line as potentially changed.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str] | None:
    """One bounded git call; any failure (timeout, no git, bad cwd) is ``None``."""
    try:
        return subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception:
        return None


def changed(
    root: Path, base: str, head: str
) -> tuple[list[str], dict[str, list[tuple[int, int]]], str | None, str]:
    """(files, ranges, error, resolved_head); ranges absent = file-level."""
    resolved = head
    rev = _run_git(root, ["rev-parse", head]) if head and not head.startswith("-") else None
    if rev is not None and rev.returncode == 0 and rev.stdout.strip():
        resolved = rev.stdout.strip()
    if not base or not head or base.startswith("-") or head.startswith("-"):
        return [], {}, "invalid ref", resolved
    names = _run_git(root, ["diff", "--name-only", "--no-color", base, head])
    if names is None or names.returncode != 0:
        return [], {}, "git diff failed", resolved
    name_list = [ln.strip() for ln in names.stdout.splitlines() if ln.strip()]
    diff = _run_git(root, ["diff", "--unified=0", "--no-color", base, head])
    if diff is None or diff.returncode != 0:
        return name_list, {}, "git diff failed", resolved
    files: list[str] = []
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = ""
    removed = ""
    for line in diff.stdout.splitlines():
        if line.startswith("--- a/"):
            removed = line[6:]
        elif line.startswith("+++ b/"):
            current = line[6:]
            if current not in files:
                files.append(current)
        elif line.startswith("+++ /dev/null"):
            current = removed
            if current and current not in files:
                files.append(current)
        elif line.startswith("@@ ") and current:
            match = _HUNK_RE.match(line)
            if match:
                lo = int(match.group(1))
                count = int(match.group(2)) if match.group(2) else 1
                hi = lo + count - 1 if count > 0 else lo
                ranges.setdefault(current, []).append((lo, hi))
    for name in name_list:  # binary / rename-only entries have no hunks
        if name not in files:
            files.append(name)
    return files, ranges, None, resolved
