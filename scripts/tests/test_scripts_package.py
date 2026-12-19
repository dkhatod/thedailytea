"""`scripts/` is importable as a package, so one tool may name another.

ADR 0189 counts `scripts/*.py` importing `scripts/*.py` as zero: reuse is impossible by
construction, and three lanes wrote three mutation runners in one week because of it. Python would
resolve the dotted import anyway through an implicit namespace package, which is why the file and
not the import is the thing to assert: a namespace package leaves the name `scripts` shadowable by
any installed distribution that happens to be called `scripts`, and it has no `__file__` to own.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(REPO))

import scripts  # noqa: E402  # pyrefly: ignore[missing-import]
import scripts.explain_gates  # noqa: E402
import scripts.flake_report  # noqa: E402


def test_scripts_is_a_regular_package_not_a_namespace_package() -> None:
    assert scripts.__file__ is not None, "a namespace package: an installed `scripts` can shadow it"
    assert Path(scripts.__file__).resolve() == SCRIPTS / "__init__.py"


def test_two_scripts_import_in_one_process() -> None:
    """The point of the file: one tool reaches another, in one interpreter, with no path games."""
    assert scripts.explain_gates.GATES, "the first sibling module did not load"
    assert scripts.flake_report.EXIT_STABLE is not None, "the second sibling module did not load"
    assert scripts.explain_gates.__package__ == scripts.flake_report.__package__ == "scripts"
