"""The inverse question, for one file or for a branch: what reaches this through an import.

    uv run python scripts/impact.py <path>            # or: make impact FILE=<path>
    uv run python scripts/impact.py --base <ref>      # or: make impact-base BASE=<ref>

One question in two shapes, and `make verify-changed` runs the second shape rather
than computing it again:

* **a file** -- the static import graph read backwards (fan-in: who imports me)
  and forwards (fan-out: what I import), plus the tests that reach it;
* **a branch** -- the python files this tree changes against `<ref>`, the union of
  their reverse closures, and the tests that reach any of them, printed as the
  command that runs exactly those.

`scripts/seam_impact.py` answers a third thing -- "what did this *branch* touch,
which seams, and which tests *mention* them" -- a diff receipt over the seam
table, always advisory, always exit 0. The distinction that keeps them apart is
the graph, not the input: this one reads the import closure
(``tdt_test_visibility.selector_closure``), shared with `selector.py` rather than
grown again, and prints no verdict. Nothing here runs a test.

The sentence worth the script: when nothing static imports the module and no rule
below places it, a change there cannot reach a consumer. Its other half is the
empty selection -- a change the graph reaches with no test -- and that is never a
pass: ``report_base`` prints "an empty selection is not a pass" and
``verify_changed.py`` reads the same emptiness as a fallback and runs the suite.

The **file** shape prints a sentence instead of that one when the import graph
cannot answer alone: a ``conftest.py`` (pytest loads it for every test under it,
and no import statement does), a module a test loads from its own directory
(``sys.path.insert(0, str(HERE)); from helper import x``: python puts a script's
directory first on ``sys.path``, so the sibling **is** the module the import
names), a file whose only importers are ``if TYPE_CHECKING:`` imports (a real
edge at import time, no runtime consumer), a file a declared load site opens by
path (``selector_closure.LOAD_SITES`` -- the plugin host executes a package no
import statement names), and a file a declared data edge names
(``[[visibility.data_edges]]`` -- a test opens a data file or launches a python
writer by path). The last two are **declared, not inferred**: the graph answers
static imports only, so an import-shaped edge would be a guess, while a row
naming the loader/glob/tests can be checked in one look.

The **branch** shape is a ladder, and every rung names itself in
``Selection.rule``, which the verdict line prints after ``by`` -- so this page and
the output cannot disagree:

1. ``imports`` -- the reverse closure of the changed files. A deletion seeds the
   same closure from the statements still naming the path and the files that named
   it at `base`: ``deletion (N importer(s) named it / K base-tree importer(s))``;
2. ``pytest`` -- the change is loaded rather than imported, and the clause names
   the loading: ``pytest (conftest covers N test file(s) under it)``,
   ``pytest (N changed test file(s) run themselves)``, ``pytest (a test helper in a
   test directory covers N test file(s) there)``;
3. ``declared`` -- a changed file matched by a `[visibility] data_edges` row, whose
   declared tests are selected: ``declared (N changed file(s), M declared test(s))``.

The rungs stack, joined by `` + `` in one verdict line -- ``by pytest (conftest
covers 4 test file(s) under it) + imports`` is one rule -- and that line carries
the depth cap's cost beside it (``(by <rule>; depth ≤ 4 dropped 0 file(s))``): a
bound printed beside a selection is a measurement, one hidden behind it is a proof
nobody made.

A change the ladder cannot place is a **fallback** -- ``→ cannot attribute this
change — <reason>`` -- and ``verify-changed`` runs the whole suite rather than a
selection. Four limits remain, and they are the tree's and the graph's, not the
rung's: a tree that declares no ``[visibility] path_roots`` (``no layout:``), a
file a declared load site opens that no ``[[visibility.data_edges]]`` row names
(``load site:``), a deleted path no statement or base-tree file names (``deletion:``),
and a file nothing static reaches, whose only
consumer may be a subprocess, a fixture or nobody (``no importer:``). The blind
fallback names the file and the two ways out -- declare the real consumer in
``[[visibility.data_edges]]``, or pin it with a reason in
``scripts/blind_pins.json`` -- and ``scripts/tests/test_blind_inventory.py``
refuses a new blind python file until one of the two happens.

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
from tdt_test_visibility.selector_closure import DataEdge, data_edges, is_declared  # noqa: E402
from tdt_test_visibility.selector_imports import _module_of  # noqa: E402

from scripts import impact_deletion  # noqa: E402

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
    declared_edges = [
        edge for edge in data_edges(root) if edge.tests and Path(rel).full_match(edge.glob)
    ]
    module = _module_of(rel)
    if not module:
        if declared_edges:
            for edge in declared_edges:
                print(_list_line("declared edge", list(edge.tests), f" ({edge.why})"))
            print("→ opened by path, not imported: the declared test(s) above are what a change")
            print("  to this file selects (`scripts/impact.py --base <rev>`)")
            return 0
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
    for edge in declared_edges:
        print(_list_line("declared edge", list(edge.tests), f" ({edge.why})"))
    print(_list_line("fan-out", graph.fan_out(rel)))
    # Order matters, and it is why `fan_in` is tested on the typing-only branch
    # too: `len(typing_only) == len(fan_in)` is `0 == 0` for a file nobody
    # imports, so an unguarded branch turns every unimported file into "no
    # runtime consumer".
    if not fan_in and (present or declared_edges):
        # The declared line(s) above are the answer, and they are not an import.
        if declared_edges and not present:
            print(
                "→ opened or launched by path, not imported: the declared test(s) above"
                " are what a change here selects."
            )
    elif not fan_in and Path(rel).name == "conftest.py":
        print(
            f"→ loaded implicitly by pytest for every test under {Path(rel).parent}:"
            " pytest imports it itself, so a fan-in cannot exist."
        )
    elif not fan_in and Path(rel).parent.as_posix() in test_directories(
        [path for path in graph.files() if selector._is_test_file(path)], graph.layout.scan_roots
    ):
        # The branch-shaped answer selects the directory's tests for exactly this file
        # (`select`, the pytest rung), so the single-file answer says the same thing: a file a
        # test loads by where it sits has consumers, and the sentence is not printed about it.
        print(
            f"→ no import statement names this, and it sits in a test directory"
            f" ({Path(rel).parent.as_posix()}): pytest loads the tests there, so a change here"
            " reaches them — run the tests under it."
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
        " never inferred: it is declared in selector_closure.LOAD_SITES or"
        " harness.toml [[visibility.data_edges]] and printed as declared, and"
        " the closure below still counts imports only, so the files that import"
        " a declared loader hang off that loader — run this for the loader to"
        " see them. fan-in 0 therefore means no static"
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


def _matches(path: str, edge: DataEdge) -> bool:
    """Does `edge` name this whole repo-relative path (`Path.full_match`, as load sites do)?"""
    return bool(edge.glob) and Path(path).full_match(edge.glob)


def changed_data(root: Path, base: str, edges: tuple[DataEdge, ...]) -> tuple[str, ...]:
    """Changed files (python or not) a declared data edge names, tracked or untracked, sorted.

    `D` is in the filter: a deleted declared data file is a change too, and `ACMR` alone made it
    invisible so the gate read DOC_ONLY while the tests that open the file went red.
    """
    if not edges:
        return ()
    listed = _git(root, "diff", "--name-only", "--diff-filter=ACMRD", base) + _git(
        root, "ls-files", "--others", "--exclude-standard"
    )
    files = sorted({line.strip() for line in listed.splitlines() if line.strip()})
    return tuple(path for path in files if any(_matches(path, edge) for edge in edges))


def declared_tests(matched: tuple[str, ...], edges: tuple[DataEdge, ...]) -> tuple[str, ...]:
    """The test files the declared rows for `matched` name, sorted and deduplicated."""
    return tuple(
        sorted(
            {
                test
                for edge in edges
                if edge.tests and any(_matches(path, edge) for path in matched)
                for test in edge.tests
            }
        )
    )


def load_site_files(root: Path) -> set[str]:
    """The files a declared load site opens by path.

    **Not the loader.** `host.py` is imported like any other module, so its importers are the
    real edge a change to it needs; adding it here printed `load site: backend/app/plugins/host.py
    is opened by path, not imported` for a file the graph already attributes, and handed the
    whole test tree back. The loader is still named by `declared_load_sites`, the report's question.
    """
    found: set[str] = set()
    for site in selector_closure.LOAD_SITES:
        found.update(str(path.relative_to(root)) for path in root.glob(site.glob) if path.is_file())
    return found


def test_directories(tests: list[str], scan_roots: tuple[str, ...]) -> set[str]:
    """Directories that hold at least one test file, minus the scan roots themselves.

    A `[visibility] scan_roots` entry (``scripts/``) is where the product's own modules live, so
    it is not a *test* directory even when a top-level ``test_*.py`` sits beside them: a module
    directly under it with no importer must reach the fallback, not cover every test under the
    whole root. Both the single-file sentence and the helper rung read this one set.
    """
    return {Path(path).parent.as_posix() for path in tests} - set(scan_roots)


def is_blind(
    path: str,
    graph: selector_closure.ModuleGraph,
    directories: set[str],
    load_sites: set[str],
    edges: tuple[DataEdge, ...],
    placed: set[str] | frozenset[str] = frozenset(),
) -> bool:
    """The one blind predicate: `select`'s fallback and `blind_files` share it."""
    return (
        not selector._is_test_file(path)
        and Path(path).name != "conftest.py"
        and path not in placed
        and not graph.importers_of(path)
        and path not in load_sites
        and Path(path).parent.as_posix() not in directories
        and not is_declared(path, edges)
    )


def blind_files(root: Path) -> list[str]:
    """Every non-test python file in the checkout that no selector rung attributes.

    Tracked and untracked alike, because `changed()` reads both and a new blind file must red
    `scripts/tests/test_blind_inventory.py` before it is committed.
    """
    graph = selector_closure.ModuleGraph(root)
    candidates = [path for path in graph.files() if selector._is_test_file(path)]
    directories = test_directories(candidates, graph.layout.scan_roots)
    load_sites = load_site_files(root)
    edges = data_edges(root)
    listed = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "--", "*.py")
    files = sorted({line.strip() for line in listed.splitlines() if line.strip()})
    return [path for path in files if is_blind(path, graph, directories, load_sites, edges)]


def declared_edge_problems(root: Path) -> list[str]:
    """Every problem with this checkout's declared-edge rows, one line each.

    A row is a declaration, so it must say why, name at least one test that exists as a file, and
    match at least one tracked file: the ways a declaration can silently select nothing.
    """
    problems: list[str] = list(selector_closure.data_edge_problems(root))
    listed = _git(root, "ls-files", "--cached", "--others", "--exclude-standard")
    files = sorted({line.strip() for line in listed.splitlines() if line.strip()})
    for edge in data_edges(root):
        label = edge.glob or "(empty glob)"
        if not edge.glob:
            problems.append("data edge row has an empty glob")
        if not edge.tests:
            problems.append(f"data edge {label} names no tests")
        if not edge.why.strip():
            problems.append(f"data edge {label} has no why")
        for test in edge.tests:
            if not (root / test).is_file():
                problems.append(f"data edge {label} names a test this tree does not have: {test}")
        if edge.glob and not any(_matches(path, edge) for path in files):
            problems.append(f"data edge {label} matches no tracked file")
    return problems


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
    #: How the selection was attributed -- "imports", "pytest (conftest ...)", "deletion (...)".
    #: Printed beside the command, because a reader has to know which rule chose the tests.
    rule: str = ""
    #: Python files this tree deleted against the base: a removal is part of the change even
    #: though `changed()` cannot see it, so the verdict line names them.
    removed: tuple[str, ...] = ()
    #: Non-python files a declared data edge names: kept apart from `changed` (python by
    #: contract) so a data-only branch reads both and is not called doc-only.
    data: tuple[str, ...] = ()
    #: Which runner owns `tests`: `pytest` (`make tests`, the python closure) or `frontend`
    #: (`make tests-fe`, the vitest/playwright selection). One field, so the command the gate
    #: runs and the command `--plan` prints are read from the same value.
    runner: str = "pytest"

    def cap_cost(self) -> str:
        """The depth cap's cost in the words the verdict line prints, including a zero.

        A bound that is not printed reads as a proof: `tests 12 selected of 753` with 40 files
        dropped at the cap is a smaller claim than it looks, and the reader must be able to see it.
        """
        if not self.cap_hit:
            return f"depth ≤ {selector_closure.MAX_TEST_DEPTH} dropped 0 file(s)"
        return (
            f"depth ≤ {selector_closure.MAX_TEST_DEPTH} dropped {len(self.cap_hit)} file(s),"
            " listed below and not selected"
        )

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
        target = "tests-fe" if self.runner == "frontend" else "tests"
        return f'make {target} FILES="' + " ".join(self.tests) + '"' if self.tests else ""


#: A `conftest.py` is loaded by pytest for every test under it and no import statement names it, so
#: the graph has no edge to attribute. Named here, not inferred.
_CONFTEST = "conftest.py"


def _tests_under(tests: list[str], directory: str) -> tuple[str, ...]:
    """Every test file under ``directory``: pytest's own rule for a conftest or a helper there."""
    prefix = "" if directory in ("", ".") else f"{directory}/"
    return tuple(path for path in tests if path.startswith(prefix))


def select(root: Path, base: str) -> Selection:
    """The tests that reach this tree's change against `base`, or why they cannot be trusted.

    Attribution is a ladder, and every rung names itself in `rule`:

    1. **imports** -- the reverse closure of the changed files, depth-capped (the graph's own
       answer, and the only rung that existed before 15 Dec);
    2. **pytest** -- the change is loaded by pytest rather than imported: a `conftest.py` covers
       every test under it, a changed test file is its own selection, and a helper no test imports
       covers the tests in its directory (a precise superset, said out loud);
    3. **deletion** -- a removed file's importers are the statements still in the tree plus the
       files that named it at `base`; tests that reach either through the closure are selected;
    4. **declared** -- a changed file matched by a `[visibility] data_edges` row selects the test
       files the row names (a data file a test opens, or a python writer it launches by path).

    `fallback` is the point, not a safety net: a scoped gate that silently runs fewer tests than
    the risk is worse than the slow one, so a change the ladder cannot place names itself and hands
    the whole suite back. An *empty graph* is one of those cases and is never reported as "nothing
    imports this": 20 of the 30 commits this lane measured sit in trees that predate the
    `[visibility]` declaration, where the graph holds no file at all.
    """
    touched = changed(root, base)
    # A deletion is read *before* `not touched`: the ACMR diff above cannot see a removal, so a
    # branch that only deletes arrives here with an empty change set and would otherwise read as
    # "no python changed" -- the one answer a removal makes false.
    removed = impact_deletion.deletions(root, base)
    edges = data_edges(root)
    matched = changed_data(root, base, edges)
    declared = declared_tests(matched, edges)
    # `changed()` is python-only by contract; a non-python file a declared edge names is kept in
    # `data` so a data-only branch is not read as doc-only (which would skip its guard).
    data = tuple(path for path in matched if not path.endswith(".py"))
    graph = selector_closure.ModuleGraph(root)
    candidates = [path for path in graph.files() if selector._is_test_file(path)]
    # The importers of a deleted path are the files the removal breaks: the statements still in
    # the tree name some, and the base tree names the rest that this commit edited away.
    naming = tuple(sorted({hit for path in removed for hit in graph.importers_naming(path)}))
    base_naming = impact_deletion.base_importers(root, base, removed, graph, naming, touched)
    seeds = tuple(touched) + naming + base_naming
    closure = graph.reverse_closure(seeds)
    reached = {path for path in candidates if closure.reach(path) is not None}
    # A changed test file is loaded by pytest itself, one file for one file: it is its own answer
    # and the reverse closure can never see it (nothing has to import a leaf).
    runnable = tuple(sorted(set(touched) & set(candidates)))
    universe = set(candidates)
    # A *seed* is never "reached" by the closure -- `reach` asks a file what its imports reach, and
    # an importer of a deleted path is the end of that walk -- so a seed that is itself a test is
    # its own selection. That is the deletion that breaks a test module: run that module.
    seeded = {path for path in (*naming, *base_naming) if path in universe}
    tests = tuple(sorted(reached | seeded | set(runnable) | set(declared)))
    selection = Selection(
        base=base,
        changed=tuple(touched),
        tests=tests,
        universe=len(candidates),
        importers=len(closure.by_file),
        cap_hit=tuple(closure.cap_hit),
        removed=tuple(removed),
        data=data,
    )
    if not touched and not removed and not data:
        return selection  # nothing to attribute: the static gate is the whole answer
    if not graph.layout.path_roots:
        # A checkout that declares no `[visibility] path_roots` resolves no import name at all, so
        # every file looks unimported. That is a fact about the *tree*: 20 of the 30 commits this
        # lane measured sit in trees that predate the declaration, and the sentence used to blame
        # the changed file for it.
        return replace(
            selection,
            tests=(),
            fallback=(
                f"no layout: {root}/harness/harness.toml declares no [visibility] path_roots, so"
                " no import name resolves here and nothing can be attributed -- a fact about this"
                " tree, not about the change"
            ),
        )
    if removed and not naming and not base_naming:
        return replace(
            selection,
            fallback=(
                f"deletion: {', '.join(removed[:MAX_LIST])} is gone and no import statement names"
                " it, so nothing here reaches it"
            ),
        )
    # A load site a declared data edge names is attributed by that row, not handed back: the
    # plugin packages are path-opened *and* declared (`plugins/<id>/**` -> the tests that load
    # them), and this rung used to run first, so declaring the edge selected nothing. What is
    # left is the load site with no declared row, and that one still refuses loudly.
    loaded = sorted(
        path for path in touched if path in load_site_files(root) and not is_declared(path, edges)
    )
    if loaded:
        return replace(
            selection,
            fallback=f"load site: {', '.join(loaded[:MAX_LIST])} is opened by path, not imported",
        )
    clauses: list[str] = []
    if naming:
        clauses.append(f"deletion ({len(naming)} importer(s) named it)")
    if base_naming:
        clauses.append(f"deletion ({len(base_naming)} base-tree importer(s) named it)")
    if reached:
        clauses.append("imports")
    if runnable:
        clauses.append(f"pytest ({len(runnable)} changed test file(s) run themselves)")
    if declared:
        clauses.append(
            f"declared ({len(matched)} changed file(s), {len(declared)} declared test(s))"
        )
    conftest = [path for path in touched if Path(path).name == _CONFTEST]
    if conftest:
        covered = tuple(
            path
            for directory in sorted({Path(one).parent.as_posix() for one in conftest})
            for path in _tests_under(candidates, directory)
        )
        tests = tuple(sorted(set(tests) | set(covered)))
        clauses.append(f"pytest (conftest covers {len(covered)} test file(s) under it)")
    # A helper a test loads from its own directory is an *import* and is resolved by the graph
    # (`ModuleGraph._roots_for`). What is left here is a module in a test directory that no test
    # names at all: pytest-loadable by where it sits, so the directory's tests are the superset.
    directories = test_directories(candidates, graph.layout.scan_roots)
    helpers = [
        path
        for path in touched
        if not selector._is_test_file(path)
        and not graph.importers_of(path)
        and Path(path).parent.as_posix() in directories
    ]
    if helpers:
        covered = tuple(
            path
            for directory in sorted({Path(one).parent.as_posix() for one in helpers})
            for path in _tests_under(candidates, directory)
        )
        tests = tuple(sorted(set(tests) | set(covered)))
        clauses.append(
            f"pytest (a test helper in a test directory covers {len(covered)} test file(s) there)"
        )
    # The blind set is computed *last* and checked before anything is returned: a change with one
    # attributed file and one file nothing reaches is not attributable, and returning the half that
    # worked would silently run fewer tests than the risk -- the defect this gate exists to avoid.
    placed = set(naming) | set(base_naming) | set(runnable) | set(conftest) | set(helpers)
    load_sites = load_site_files(root)
    blind = [
        path for path in touched if is_blind(path, graph, directories, load_sites, edges, placed)
    ]
    if blind:
        return replace(
            selection,
            tests=tests,
            fallback=(
                f"no importer: nothing static reaches {', '.join(blind[:MAX_LIST])}, so its only"
                " consumer is a subprocess, a fixture, or nobody -- and the graph cannot say"
                " which. Name the real consumer: declare it in harness/harness.toml"
                " [[visibility.data_edges]] (glob, tests, why) or, when there is none, pin it"
                " with a reason in scripts/blind_pins.json; until then the gate runs the whole"
                " suite"
            ),
        )
    return replace(selection, tests=tests, rule=" + ".join(clauses) or "imports")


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
        if found.data:
            print(_list_line("data", list(found.data)))
        print(f"→ cannot attribute this change — {found.fallback}")
        print("  So the selection is not the answer and the floor is the suite: make verify-fast")
        return 0
    if not found.changed and not found.removed and not found.data:
        print("changed 0 python file(s): this tree is identical to the base for python, so there")
        print("        is nothing to select and this is not a pass — nothing was measured.")
        return 0
    print(_list_line("changed", list(found.changed)))
    if found.removed:
        print(_list_line("removed", list(found.removed)))
    if found.data:
        print(_list_line("data", list(found.data), " (declared edges in harness/harness.toml)"))
    print(
        f"closure: {found.importers} file(s) import the changed set within"
        f" {selector_closure.MAX_TEST_DEPTH} edge(s)"
    )
    # The verdict line carries the cap's cost as well as the count, so "12 of 753" can never be
    # read as "the other 741 are safe": a bound printed beside a selection is a measurement, and a
    # bound hidden behind it is a proof nobody made.
    print(
        f"tests {len(found.tests)} selected of {found.universe} test file(s) in the graph"
        f" (by {found.rule or 'imports'}; {found.cap_cost()}):"
    )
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
        " a ceiling. A non-python change adds no import edge, so only importers are selected --"
        " unless `harness/harness.toml` declares a data edge for it (`[[visibility.data_edges]]`),"
        " which selects the tests that open or launch it by path."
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
