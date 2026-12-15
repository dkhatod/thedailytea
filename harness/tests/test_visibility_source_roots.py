"""`source_roots`: which repository paths the coverage lake records, and which are noise.

The filter has two halves that change for different reasons — the repository's source roots, and
the test trees that sit inside them — and both are asserted here. The defect this file exists for
was one missing root: the filter named the *product* (`backend/app/` + `frontend/src/`), so no
change under `scripts/` or `harness/` could carry a coverage edge and `make quick` answered
`covered 0/1` + exit 2 on the tooling that ran it. The ingest path itself (which writes the rows
this predicate admits) is `test_visibility_coverage.py`'s: it already proves the plumbing, and
the fed lake proves the end of it.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "harness" / "bin"))

from tdt_test_visibility.source_roots import relative_source  # noqa: E402


def test_the_source_roots_are_the_repositorys_and_the_tests_inside_them_are_not(
    tmp_path: Path,
) -> None:
    """Every repository source root records an edge; its `tests/` tree never does.

    Widening the roots alone would trade one wrong filter for the opposite defect:
    `harness/tests/**` and `scripts/tests/**` sit *inside* the new roots, and
    `git ls-files scripts harness` counts 144 such files. Both halves are asserted, so neither
    can be dropped again.
    """
    repo = tmp_path / "repo"
    repo.mkdir()

    def rel(filename: str) -> str | None:
        return relative_source(str(repo / filename), repo)

    # A change under any repository source root can have an edge.
    assert rel("backend/app/mod.py") == "backend/app/mod.py"
    assert rel("frontend/src/widget.ts") == "frontend/src/widget.ts"
    assert rel("scripts/quick.py") == "scripts/quick.py"
    tool = "harness/bin/tdt_test_visibility/coverage_collect.py"
    assert rel(tool) == tool
    # ... and the noise stays out, including the test trees those roots contain.
    assert rel("harness/tests/test_quick.py") is None
    assert rel("scripts/tests/test_quick.py") is None
    assert rel("harness/devx/tests/test_worklog_lint.py") is None
    assert rel("backend/tests/test_mod.py") is None
    assert rel("scripts/conftest.py") is None
    # Stdlib and installed packages are not repository source either.
    assert relative_source("/usr/lib/python3.13/json.py", repo) is None
    assert rel(".venv/lib/site-packages/x.py") is None
