"""The inverse question, for one file or for a branch: what reaches this through an import.

    uv run python scripts/impact.py <path>            # or: make impact FILE=<path>
    uv run python scripts/impact.py --base <ref>      # or: make impact-base BASE=<ref>

One question in two shapes, and `make verify-changed` runs the second shape rather
than computing it again:

* **a file** -- the static import graph read backwards (fan-in: who imports me)
  and forwards (fan-out: what I import), plus the tests that reach it;
* **a branch** -- the python files this tree changes against `<ref>`, the union of
  their reverse closures, and the tests that reach any of them, printed as the
  command that runs exactly those. When the graph cannot attribute a change (a
  deletion, a `conftest.py`, a declared load site, a file nothing imports) it says
  so: the selection is then not the answer, and `verify-changed` runs the suite.

`scripts/seam_impact.py` answers a third thing -- "what did this *branch* touch,
which seams, and which tests *mention* them" -- a diff receipt over the seam
table, always advisory, always exit 0. The distinction that keeps them apart is
the graph, not the input: this one reads the import closure
(``tdt_test_visibility.selector_closure``), shared with `selector.py` rather than
grown again, and prints no verdict. Nothing here runs a test.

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
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "harness" / "bin"
# ROOT first, and *ahead* of `harness/bin`: `harness/bin/harness.py` is a module, so a path where
# `bin` precedes the root turns `import harness.core` into "harness is not a package". Re-inserted
# rather than appended, so the order holds whoever imported this file.
for entry in (str(BIN), str(ROOT)):
    if entry in sys.path:
        sys.path.remove(entry)
    sys.path.insert(0, entry)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT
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


def _git(root: Path, *args: str) -> str:
    """One git command's stdout, or `""` -- a tree with no git is a tree with no changed files."""
    try:
        done = proc.run(("git", *args), cwd=root)
    except OSError:
        return ""
    return done.stdout if done.code == 0 else ""


def changed(root: Path, base: str) -> list[str]:
    """The python files this tree changes against `base`, tracked or untracked, sorted.

    The same two commands `make verify-static-changed` runs (`Makefile::verify-static-changed`),
    because the question is the same one -- *what did this branch touch* -- and two answers to it
    would drift apart. The target is cited by name because a line number here outlived three
    insertions above it: this sentence named line 198 while the recipe had moved.
    """
    tracked = _git(root, "diff", "--name-only", "--diff-filter=ACMR", base, "--", "*.py")
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "--", "*.py")
    return sorted({line.strip() for line in (tracked + untracked).splitlines() if line.strip()})


@dataclass(frozen=True)
class Selection:
    """What a branch's change selects, and -- the honest half -- when it cannot be attributed.

    One value, two renderings: `impact-base` prints it and `verify-changed` runs it, so the command
    a lane is shown and the command a gate runs cannot disagree.
    """

    base: str
    changed: tuple[str, ...]
    tests: tuple[str, ...]
    universe: int
    importers: int
    cap_hit: tuple[str, ...] = ()
    #: Why the selector cannot be trusted with this change, in the words the gate prints. Empty
    #: means every changed file is attributed and the selection is the answer.
    fallback: str = ""

    def files_arg(self) -> str:
        """`make`'s `FILES=` argument as an argv word: `verify-changed` hands it to make directly.

        The quotes matter and they are *not* here on purpose: a child started without a shell takes
        `FILES="a b"` literally, quotes included, so the unquoted form is the one that runs.
        """
        return "FILES=" + " ".join(self.tests)

    def command(self) -> str:
        """The same selection as the line a lane types, or `""` when it is empty.

        One join, two presentations: a shell strips the quotes, so the *printed* form carries them
        and the executed one does not. Two joins would be two renderings, and the day they
        disagreed a lane would be shown a command that is not the gate.
        """
        return 'make tests FILES="' + " ".join(self.tests) + '"' if self.tests else ""


#: A `conftest.py` is loaded by pytest for every test under it and no import statement names it, so
#: the graph has no edge to attribute. Named here, not inferred.
_CONFTEST = "conftest.py"


def _load_site_files(root: Path) -> set[str]:
    """The files a declared load site opens by path, and the loader that opens them.

    The plugin host executes a package no import statement names: an import graph is blind to it by
    construction, so a change under one of those globs has no edge and must not be scoped.
    """
    found: set[str] = set()
    for site in selector_closure.LOAD_SITES:
        found.update(str(path.relative_to(root)) for path in root.glob(site.glob) if path.is_file())
        found.add(site.loader)
    return found


def _deletions(root: Path, base: str) -> list[str]:
    """The `.py` files this tree deleted against `base`: a removal changes who is reachable."""
    status = _git(root, "diff", "--name-status", "--diff-filter=D", base, "--", "*.py")
    return sorted(line.split("\t", 1)[1] for line in status.splitlines() if "\t" in line)


def select(root: Path, base: str) -> Selection:
    """The tests that reach this tree's change against `base`, or why they cannot be trusted.

    The fallback is the point, not a safety net: a scoped gate that silently runs fewer tests than
    the risk is worse than the slow one, so every case the graph cannot attribute names itself and
    hands the whole suite back.
    """
    touched = changed(root, base)
    graph = selector_closure.ModuleGraph(root)
    closure = graph.reverse_closure(touched)
    candidates = [path for path in graph.files() if selector._is_test_file(path)]
    tests = tuple(path for path in candidates if closure.reach(path) is not None)
    selection = Selection(
        base=base,
        changed=tuple(touched),
        tests=tests,
        universe=len(candidates),
        importers=len(closure.by_file),
        cap_hit=tuple(closure.cap_hit),
    )
    # A deletion is checked *before* `not touched`: the ACMR diff above cannot see a removal, so a
    # branch that only deletes arrives here with an empty change set and would otherwise read as
    # "no python changed" -- the one answer a removal makes false.
    removed = _deletions(root, base)
    if removed:
        return replace(selection, fallback=f"deletion: {', '.join(removed[:MAX_LIST])} is gone")
    if not touched:
        return selection  # nothing to attribute: the static gate is the whole answer
    conftest = [path for path in touched if Path(path).name == _CONFTEST]
    if conftest:
        return replace(
            selection,
            fallback=f"conftest: {', '.join(conftest)} is loaded for every test under it",
        )
    loaded = sorted(set(touched) & _load_site_files(root))
    if loaded:
        return replace(
            selection,
            fallback=f"load site: {', '.join(loaded[:MAX_LIST])} is opened by path, not imported",
        )
    blind = [
        path
        for path in touched
        if not selector._is_test_file(path) and not graph.importers_of(path)
    ]
    if blind:
        return replace(
            selection,
            fallback=(
                f"no importer: nothing static reaches {', '.join(blind[:MAX_LIST])}, so its only"
                " consumer is a subprocess, a fixture, or nobody -- and the graph cannot say which"
            ),
        )
    return selection


def report_base(root: Path, base: str) -> int:
    """Changed files against `base` -> their reverse closure -> the tests, as one command line."""
    if not _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"):
        print(f"impact-base: no such revision: {base}", file=sys.stderr)
        return 2
    head = _git(root, "rev-parse", "--short", "HEAD").strip() or "unknown"
    found = select(root, base)
    print(f"# impact-base — {base} .. {head}")
    if found.fallback:
        # Printed first, because it can be the *only* thing there is to say: a pure deletion has no
        # file in the change set and is still a change.
        print(_list_line("changed", list(found.changed)))
        print(f"→ cannot attribute this change — {found.fallback}")
        print("  So the selection is not the answer and the floor is the suite: make verify-fast")
        return 0
    if not found.changed:
        print("changed 0 python file(s): this tree is identical to the base for python, so there")
        print("        is nothing to select and this is not a pass — nothing was measured.")
        return 0
    print(_list_line("changed", list(found.changed)))
    print(
        f"closure: {found.importers} file(s) import the changed set within"
        f" {selector_closure.MAX_TEST_DEPTH} edge(s)"
    )
    print(f"tests {len(found.tests)} selected of {found.universe} test file(s) in the graph:")
    for path in found.tests:
        print(f"  - {path}")
    if found.cap_hit:
        print(
            f"cap hit: {len(found.cap_hit)} file(s) reach the changed set through more than"
            f" {selector_closure.MAX_TEST_DEPTH} import edges and are NOT selected: "
            + ", ".join(found.cap_hit[:MAX_LIST])
        )
    print()
    if not found.tests:
        print("→ no test reaches these files through an import, and nothing is left unattributed:")
        print("  the change is in a file nothing exercises, and an empty selection is not a pass.")
        return 0
    print("run: " + found.command())
    print(
        "\nLimits: the closure is static AST imports, depth-capped at"
        f" {selector_closure.MAX_TEST_DEPTH}, so a test that reaches a changed file through a"
        " fixture or a string-bound module is invisible here and this selection is a floor, never"
        " a ceiling. A non-python change is in `changed` but adds no import edge: only the files"
        " that import it are selected."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "path", metavar="FILE", nargs="?", help="repo-relative file to read the graph for"
    )
    parser.add_argument(
        "--base",
        metavar="REV",
        help="answer instead for every file this tree changes against REV, and print the tests",
    )
    parser.add_argument(
        "--root", metavar="PATH", help="checkout to inspect (default: this script's repository)"
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else ROOT
    if bool(args.path) == bool(args.base):
        print(
            "impact: name a FILE, or --base REV — one input contract, and not both", file=sys.stderr
        )
        return 2
    if args.base:
        return report_base(root, args.base)
    return report(root, args.path.strip().removeprefix("./"))


if __name__ == "__main__":
    sys.exit(main())
