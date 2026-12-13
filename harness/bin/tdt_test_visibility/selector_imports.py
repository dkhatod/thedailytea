"""Import-channel helpers for ``selector.py``: module mapping, AST import
extraction, hit matching and import-candidate discovery.

Split from selector.py so it stays under its size ceiling (cf. lake.py /
federation.py). selector.py imports these names, so they remain reachable
as ``selector._module_of`` etc. ``_is_test_file`` stays in selector.py (it
classifies for every channel, not only this one) and is passed in.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path


def _module_of(path: str) -> str:
    """Dotted import name for a python file, sys.path roots stripped.

    ``backend/`` and ``harness/bin/`` are the roots tests import from
    (``app.composition.walk``, ``tdt_test_visibility.selector``);
    ``__init__.py`` maps to its package. Non-python files have no module.
    """
    if not path.endswith(".py"):
        return ""
    parts = path[: -len(".py")].split("/")
    if parts[-1] == "__init__":
        parts.pop()
    if parts[:1] == ["backend"] or parts[:1] == ["harness"]:
        parts = parts[1:]
        if parts[:1] == ["bin"]:
            parts = parts[1:]
    return ".".join(part for part in parts if part)


def _imports_of(root: Path, rel_file: str) -> set[str]:
    """Every absolute module a python test file imports (AST, any nesting).

    ``from package import submodule`` contributes both names. Relative
    imports are skipped: they cannot be resolved without the package.
    """
    try:
        tree = ast.parse((root / rel_file).read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return set()
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module)
            mods.update(f"{node.module}.{alias.name}" for alias in node.names if alias.name != "*")
    return mods


def _import_hits(imports: set[str], changed_modules: list[str]) -> list[str]:
    """Changed modules an import set binds, by dotted-prefix match.

    Exact, or a submodule prefix either way (changed package via a
    submodule; parent package re-exporting the changed submodule).
    One-component prefixes (``app``) are too broad to count.
    """
    hits: list[str] = []
    for module in changed_modules:
        for imp in imports:
            if (
                imp == module
                or (imp.startswith(module + ".") and module.count(".") >= 1)
                or (module.startswith(imp + ".") and imp.count(".") >= 1)
            ):
                hits.append(module)
                break
    return hits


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
