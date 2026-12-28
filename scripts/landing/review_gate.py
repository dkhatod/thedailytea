"""The blind review-verdict gate: a code diff owes a landable verdict, docs/config does not.

Split out of land_check.py to keep that module inside its 700-line ceiling while the CI checks
job adds --without-owner-tests; land_check re-exports the names so existing callers and tests
keep one entry point.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

Runner = Callable[..., Ran]
NOT_MEASURED = 2
REVIEWS = Path("harness-local/review/verdicts")
CODE_SUFFIXES = (
    ".py",
    ".pyi",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".cjs",
    ".svelte",
    ".css",
    ".html",
    ".sh",
    ".sql",
    ".j2",
    ".jinja",
)
CODE_NAMES = ("Makefile", "Dockerfile")
CODE_PATTERNS = (re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"),)


def _git(root: Path, *args: str, run: Runner = proc.run) -> Ran:
    return run(("git", *args), cwd=root, timeout=60)


def is_code(path: str) -> bool:
    """Whether a changed path owes a review verdict: code, not docs/config/evidence."""
    return (
        path.endswith(CODE_SUFFIXES)
        or Path(path).name in CODE_NAMES
        or any(pattern.match(path) for pattern in CODE_PATTERNS)
    )


def lane_stem(lane: str) -> str:
    """`lane/x` or `x` -> `x`: the verdict file's stem, or empty for a name that escapes the dir."""
    stem = lane.removeprefix("lane/")
    if not stem or "/" in stem or "\\" in stem or ".." in stem:
        return ""
    return stem


def review_gate(base: str, lane: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """A code diff needs a landable blind-review verdict; docs/config only owes none."""
    stem = lane_stem(lane)
    if not stem:
        return NOT_MEASURED, f"NOT MEASURED: {lane!r} is not a lane name (one path segment)"
    ran = _git(root, "diff", "--name-only", f"{base}..HEAD", run=run)
    if ran.code != 0:
        return NOT_MEASURED, f"NOT MEASURED: git diff against {base} failed (exit {ran.code})"
    code = [one for one in ran.stdout.splitlines() if one.strip() and is_code(one)]
    if not code:
        return 0, "no code path in the diff — no verdict owed"
    rel = REVIEWS / f"{stem}.json"
    try:
        data = review_verdict.load(root / rel)
        return 0, review_verdict.check(data)
    except FileNotFoundError:
        return NOT_MEASURED, (
            f"NOT MEASURED: {len(code)} code path(s) in the diff and no {rel}: the reviewer "
            "writes it (scripts/review_verdict.py)"
        )
    except review_verdict.Refused as refused:
        return 1, f"{rel}: {refused.reason}"
