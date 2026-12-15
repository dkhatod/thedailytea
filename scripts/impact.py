"""The inverse question: for one named file, what imports it and what it imports.

    uv run python scripts/impact.py <path>            # or: make impact FILE=<path>

`scripts/seam_impact.py` answers "what did this *branch* touch, which seams, and
which tests mention them" -- a diff receipt over the seam table, always
advisory, always exit 0. This script answers a different question about one
path: **the static import graph read backwards** (fan-in: who imports me) and
forwards (fan-out: what I import), plus the tests that reach the file through
the same reverse closure `selector.py` selects with. It shares that graph with
the selector (``tdt_test_visibility.selector_closure``) rather than growing a
second one, which is why it is a separate script and not a flag on the receipt:
one input contract (a git range vs a path), one question, one output.

The sentence worth the script: when nothing static imports the module, a
change there cannot reach a consumer -- and the same reading is what makes a
deletion safe. Three exceptions are printed instead of that sentence: a
``conftest.py`` (pytest loads it for every test under it, and no import
statement does), a file whose only importers are ``if TYPE_CHECKING:``
imports (a real edge at import time, no runtime consumer), and a file a
declared load site opens by path (``selector_closure.LOAD_SITES`` -- the
plugin host executes a package no import statement names). The last one is
**declared, not inferred**: the graph answers static imports only, so an
import-shaped edge would be a guess, while a row naming the loader file, the
glob it opens and the line that does it can be checked in one look.

Exit codes: 0 = printed; 2 = usage error (missing path, a directory, an
unreadable graph).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "harness" / "bin"
if str(BIN) not in sys.path:
    sys.path.insert(0, str(BIN))

from tdt_test_visibility import selector, selector_closure  # noqa: E402
from tdt_test_visibility.selector_imports import _module_of  # noqa: E402

MAX_LIST = 40


def _list_line(label: str, paths: list[str], note: str = "") -> str:
    shown = ", ".join(paths[:MAX_LIST]) or "—"
    more = f"  …and {len(paths) - MAX_LIST} more" if len(paths) > MAX_LIST else ""
    return f"{label} {len(paths)}{note}: {shown}{more}"


def report(root: Path, rel: str) -> int:
    target = root / rel
    if target.is_dir():
        print(f"impact: is a directory: {rel} (name a file inside it)", file=sys.stderr)
        return 2
    if not target.is_file():
        print(f"impact: no such file: {rel}", file=sys.stderr)
        return 2
    print(f"# impact — {rel}")
    module = _module_of(rel)
    if not module:
        print("module: none — not a python module, so the import graph cannot")
        print("        answer fan-in for it (a frontend or data file's consumers")
        print("        are call sites, not imports)")
        return 0
    print(f"module: {module}")

    graph = selector_closure.ModuleGraph(root)
    fan_in = graph.fan_in(rel)
    typing_only = set(graph.typing_only_importers_of(rel))
    note = f" ({len(typing_only)} typing-only)" if typing_only else ""
    # Declared load sites (row, loader present in this tree). A consumer that is
    # an import stays on the fan-in line; one that is a path is a separate fact
    # and gets its own line, so neither number can be read as the other.
    declared = graph.declared_load_sites(rel)
    present = [site for site, here in declared if here]
    for site, here in declared:
        if not here:
            print(
                f"declared load site {site.loader} is a file this tree does not have,"
                f" so nothing here can be said to load {site.glob}:"
                " the row and the tree disagree, and a declaration is not an edge."
            )
    if fan_in or not present:
        print(_list_line("fan-in", fan_in, note))
    for site in present:
        print(
            f"fan-in {len(present)} (declared load site): {site.loader}"
            f" — loaded by path ({site.where}), not by an import"
        )
    print(_list_line("fan-out", graph.fan_out(rel)))
    # Order matters, and it is why `fan_in` is tested on the typing-only branch
    # too: `len(typing_only) == len(fan_in)` is `0 == 0` for a file nobody
    # imports, so an unguarded branch turns every unimported file into "no
    # runtime consumer".
    if not fan_in and present:
        pass  # the declared line above is the answer, and it is not an import
    elif not fan_in and Path(rel).name == "conftest.py":
        print(
            f"→ loaded implicitly by pytest for every test under {Path(rel).parent}:"
            " pytest imports it itself, so a fan-in cannot exist."
        )
    elif not fan_in:
        print("→ nothing imports this; a change here cannot reach a consumer.")
    elif len(typing_only) == len(fan_in):
        print("→ no runtime consumer: every importer above is a TYPE_CHECKING-only")
        print("  import, so nothing loads this module when the code runs.")

    closure = graph.reverse_closure([rel])
    reached = [
        (rel_test, closure.reach(rel_test))
        for rel_test in graph.files()
        if selector._is_test_file(rel_test)
    ]
    tests = [(path, hit) for path, hit in reached if hit is not None]
    print(
        f"tests {len(tests)} reached through the import closure"
        f" (depth ≤ {selector_closure.MAX_TEST_DEPTH}):"
    )
    for path, hit in tests:
        print(f"  - {path} (depth {hit[1] if hit else 0})")
    if closure.cap_hit:
        print(
            f"cap hit: {len(closure.cap_hit)} file(s) reach this through more than"
            f" {selector_closure.MAX_TEST_DEPTH} import edges and are NOT selected: "
            + ", ".join(closure.cap_hit[:MAX_LIST])
        )
    print()
    print(
        "Limits: static AST imports only — a module bound through a string or"
        " importlib is invisible, and a test that reaches this file through a"
        " fixture, not an import, is not an edge. pytest loads every"
        " conftest.py for the tests under it without an import statement, and"
        " an `if TYPE_CHECKING:` import is a real edge with no runtime consumer"
        " (counted on the fan-in line). A consumer that is not an import is"
        " never inferred: it is declared in selector_closure.LOAD_SITES and"
        " printed as declared, and the closure below still counts imports only,"
        " so the files that import a declared loader hang off that loader — run"
        " this for the loader to see them. fan-in 0 therefore means no static"
        " importer, not 'safe to delete' without those checks."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", metavar="FILE", help="repo-relative file to read the graph for")
    parser.add_argument(
        "--root", metavar="PATH", help="checkout to inspect (default: this script's repository)"
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else ROOT
    return report(root, args.path.strip().removeprefix("./"))


if __name__ == "__main__":
    sys.exit(main())
