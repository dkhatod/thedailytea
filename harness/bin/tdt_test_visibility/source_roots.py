"""Which repository paths the lake records: the source roots, and the noise inside them.

The collector's filter needs two facts and they change for different reasons, so both are data
here and the predicate is one function. It lives beside the collector rather than inside it
because the earlier version got the first fact wrong for two days: `_SOURCE_PREFIXES` was the
*product's* horizon (`backend/app/` + `frontend/src/`), so no change under `scripts/` or
`harness/` could ever carry a coverage edge, and `make quick` answered `covered 0/1` + exit 2 on
the tooling that ran it. A repository that grows a fifth source root adds one string below.
"""

from __future__ import annotations

import os
from pathlib import Path

#: The repository's own source roots. A change under any of them can have a coverage edge.
SOURCE_ROOTS = ("backend/app/", "frontend/src/", "scripts/", "harness/")

#: Inside a source root, a test tree or a test file is still measurement noise, and this half of
#: the rule is not implied by the roots: `harness/` and `scripts/` each carry a `tests/` tree.
TEST_DIR = "tests"


def is_test_path(posix: str) -> bool:
    """Whether a repo-relative path is a test: a `tests/` part, `test_*.py`, or a conftest."""
    parts = posix.split("/")
    name = parts[-1]
    return TEST_DIR in parts[:-1] or name.startswith("test_") or name == "conftest.py"


def relative_source(filename: str, repo_root: Path) -> str | None:
    """The repo-relative source path a measured file stands for, or ``None`` if it is noise.

    ``None`` covers three cases with one answer on purpose: outside the repository, inside it but
    under no source root (stdlib, site-packages, docs), or a test file — none of them is an edge
    the selector may read.
    """
    raw = Path(filename)
    if raw.is_absolute():
        try:
            relative = raw.resolve().relative_to(repo_root.resolve())
        except ValueError:
            return None
    else:
        relative = Path(os.path.normpath(str(raw)))
        if relative.as_posix().startswith("../"):
            return None
    posix = relative.as_posix()
    if not posix.startswith(SOURCE_ROOTS) or is_test_path(posix):
        return None
    return posix
