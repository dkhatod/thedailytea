"""The library may not reach the product, and no linter can see the way it used to.

`terminal.py` loaded `scripts/static_delta.py` by filesystem path at import time to borrow the
repo's one ANSI/OSC-8 stripper, and returned `None` if the path moved — so a packaged tool or a
moved script would have silently stopped stripping colour, which is the failure that already cost
this repo a verdict (`9e4ea688`: colour defeated a regex and a red tree read as clean). That edge
has **no import statement**, so `import-linter` cannot see it, `ruff` cannot see it and no type
checker can see it: the edge list is not what the AST says.

So this file scans the library's own syntax for the shapes that reach outside it — a file loader, a
product directory in a path, a product import — and requires the stripper to have one owner.
The one product-aware module is named, once, and it is the same module `import-linter` names
(`route_map`, which builds the product app to answer "which handler serves this route").
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
LIBRARY = REPO / "harness" / "bin" / "tdt_test_visibility"
# Appended, not inserted at 0: `harness/bin/harness.py` would shadow the `harness` package, and a
# full-directory run then cannot import `harness.core` (13 Dec).
sys.path.append(str(LIBRARY.parent))

#: The library's one declared edge into the product: it imports `app.config`/`app.main` and appends
#: `backend/` to `sys.path` so it can build the app with a dead database URL. Named here once and in
#: the `import-linter` contract, so neither gate can drift from the other silently.
PRODUCT_AWARE = "route_map.py"

#: Calls that read a file without importing it. None of them belongs in a library.
LOADERS = frozenset({"spec_from_file_location", "SourceFileLoader", "run_path", "exec_module"})

#: The one product directory no library module may reach into at all. `backend`, `frontend` and
#: `app` are legitimate *strings* here: reports name repo-relative paths such as `backend/app/x.py`,
#: so a rule over those words is an allowlist of eight files and a false confidence. `scripts/` is
#: the directory the library actually read *files* from, and it is what `9e4ea688` came through; a
#: product *import* is the other gate, `test_no_library_module_imports_the_product_app`.
PRODUCT_ONLY_DIRS = frozenset({"scripts"})


def library_files() -> list[Path]:
    """Every module of the library, recursively, excluding caches."""
    return sorted(
        path for path in LIBRARY.rglob("*.py") if "__pycache__" not in path.parts and path.is_file()
    )


def relative(path: Path) -> str:
    return path.relative_to(LIBRARY).as_posix()


def where(path: Path, node: ast.AST) -> str:
    """`file:line` for a node found by `ast.walk` (which types its items as bare `AST`)."""
    return f"{relative(path)}:{getattr(node, 'lineno', 0)}"


def test_the_scan_finds_the_library() -> None:
    """Measures nothing is not green: an empty scan would pass every rule below."""
    found = library_files()
    assert len(found) > 30, (
        f"the scanner found {len(found)} library modules; it is looking elsewhere"
    )


def test_no_library_module_loads_a_file_by_path() -> None:
    offenders: list[str] = []
    for path in library_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                if name in LOADERS:
                    offenders.append(f"{where(path, node)} calls {name}()")
    assert not offenders, (
        "the library reads a file by path instead of importing it: "
        + ", ".join(offenders)
        + ". Move what is being loaded into the library (or have its owner import the library) — "
        + "a "
        "path load passes every linter and degrades silently when the path moves (9e4ea688)."
    )


def test_no_library_module_reaches_into_scripts() -> None:
    offenders: list[str] = []
    for path in library_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and node.value in PRODUCT_ONLY_DIRS:
                offenders.append(f"{where(path, node)} names {node.value!r}")
    assert not offenders, (
        "a library module reaches for a product directory: "
        + ", ".join(offenders)
        + ". The library owns what it needs; a product script imports the library, "
        + "never the reverse."
    )


def test_no_library_module_imports_the_product_app() -> None:
    """The same fact as the `import-linter` contract, stated where a lone module can be read."""
    offenders: list[str] = []
    for path in library_files():
        if relative(path) == PRODUCT_AWARE:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            if any(name == "app" or name.startswith("app.") for name in names):
                offenders.append(f"{where(path, node)} imports {names[0]}")
    assert not offenders, "the library imports the product app: " + ", ".join(offenders)


def test_one_module_owns_the_ansi_stripper() -> None:
    """A second copy already drifted (`vitest_list`), so the owner is counted, not assumed."""
    owners = [
        relative(path) for path in library_files() if "x1b" in path.read_text(encoding="utf-8")
    ]
    assert owners == ["text.py"], f"the ANSI pattern is defined in {owners}, not one owner"


#: Two lines of a real ruff log (commit 9e4ea688's class of failure): SGR colour and an OSC-8
#: hyperlink. Quoted here rather than read from the evidence folder, which a fresh worktree lacks.
HOSTILE = (
    "\x1b[1m\x1b[91m\x1b]8;;https://docs.astral.sh/ruff/rules/f-string-missing-placeholders"
    "\x1b\\F541\x1b]8;;\x1b\\\x1b[0m [\x1b[1m\x1b[96m*\x1b[0m]\x1b[1m"
    " f-string without any placeholders"
    "\x1b[0m\n"
    "   \x1b[1m\x1b[94m--> \x1b[0mharness-local/probe.py:183:9"
)


def test_the_owner_strips_every_escape_in_the_real_line() -> None:
    from tdt_test_visibility.text import ANSI

    assert HOSTILE.count("\x1b") == 15, "the fixture lost an escape, so the strip below is trivial"
    assert ANSI.sub("", HOSTILE).count("\x1b") == 0


@pytest.mark.parametrize("script", ["scripts/static_delta.py"])
def test_the_product_script_imports_the_owner_and_keeps_no_pattern(script: str) -> None:
    """The direction is inverted: the script imports the library, not the reverse."""
    source = (REPO / script).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {
        (alias.name, node.module)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
        for alias in node.names
    }
    assert ("ANSI", "tdt_test_visibility.text") in imported, (
        f"{script} no longer imports the canonical stripper; it must not keep its own"
    )
    assert "\x1b" not in source, f"{script} still defines an ANSI pattern of its own"
