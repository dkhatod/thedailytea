"""Import-channel helpers for ``selector.py``: module mapping and the
candidate test universe.

Split from selector.py so it stays under its size ceiling (cf. lake.py /
federation.py). The *edge* half of the channel -- parsing a file's imports
and matching them against changed modules, relative imports included -- moved
to ``selector_closure.py`` when the closure arrived: an edge is the graph's
fact, and a file that imports ``.sibling`` is an edge the graph must not lose
(``make impact`` would otherwise answer "nothing imports this" for half the
harness). ``_is_test_file`` lives in selector_common and selector.py re-exports
it (it classifies for every channel, not only this one) and is passed in.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path


def _module_of(path: str) -> str:
    """Dotted import name for a python file, sys.path roots stripped.

    ``backend/`` and the repository root are the roots tests import from
    (``app.composition.walk``, ``tools.test_visibility.selector``);
    ``__init__.py`` maps to its package. Non-python files have no module.

    A root that is itself a package keeps its name: ``harness/__init__.py`` is
    ``harness``, and stripping the root left nothing, so ``make impact`` said
    "not a python module" about a file with 95 static importers.
    """
    if not path.endswith(".py"):
        return ""
    parts = path[: -len(".py")].split("/")
    if parts[-1] == "__init__":
        parts.pop()
    if parts[:1] and parts[0] in ("backend", "harness"):
        if len(parts) == 1:
            return parts[0]
        parts = parts[1:]
        if parts[:1] == ["bin"]:
            parts = parts[1:]
    return ".".join(part for part in parts if part)


def _import_candidates(
    root: Path, universe_by_file: dict[str, list[str]], is_test_file: Callable[[str], bool]
) -> set[str]:
    """Candidate python test files for the import channel: universe files
    plus ``backend/tests`` on disk (nodeids for files the lake has not
    seen are discovered by the caller)."""
    candidates = {rel for rel in universe_by_file if rel.endswith(".py") and is_test_file(rel)}
    tests_root = root / "backend" / "tests"
    if tests_root.is_dir():
        candidates.update(
            p.relative_to(root).as_posix() for p in tests_root.rglob("*.py") if is_test_file(p.name)
        )
    return candidates
