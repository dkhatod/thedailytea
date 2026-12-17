"""The module import graph read as a closure: ``C <- B <- A``, with a depth.

`selector_imports.py` answers *what does this one file import*; this module
answers *who reaches this file, and how far away*. They were one module until
the closure arrived: the per-file AST helpers are short pure string work, while
the graph needs a repo-wide text scan with a per-call memo, a depth cap and a
cost model of its own. `selector.py` was at its ceiling too, so the seam had to
go somewhere: here.

**One identity per module: the file.** Names are guessed from a path, and the
same file has several names depending on the sys.path root a caller chose --
`scripts/lanes.py` is `scripts.lanes` from the repository and plain `lanes` to
every sibling script, `harness/bin/tdt_test_visibility/lake.py` is
`tdt_test_visibility.lake` to a test and `bin.tdt_test_visibility.lake` from
nowhere. Matching names loses edges and then prints *"nothing imports this"*
about a file half the scripts import, which is the one sentence this graph
exists to make safe. So edges are resolved to **repo files** (every plausible
sys.path root is tried), and a name is only used for printing.

**Why the up-walk.** Selection asks "which tests reach the changed file", and
a test's own imports are the only place to start. That question can be
answered downwards (from each test's imports) or upwards (from the changed
file). Both read the same edges; the up-walk is what the *report* needs,
because fan-in ("what imports this") is the answer that makes a deletion safe,
and it is the same graph read backwards. One walk, two callers:
`selector.py` matches test imports against it, `scripts/impact.py` prints it.

**The cap.** An unbounded closure reaches the whole repository through package
``__init__`` files, which selects everything and therefore says nothing.
``MAX_TEST_DEPTH`` bounds the import edges a test may sit behind (4 =
test -> A -> B -> C -> changed file); when the cap truncates the answer the
frontier is reported (:attr:`ReverseClosure.cap_hit`) instead of quietly
widening the selection.

**Honest limits.** Relative imports are resolved against the file's own
package (``from .sibling import x`` is an edge); one deeper than the package
tree cannot be, and is dropped rather than guessed at. A module bound through
``importlib.import_module`` or a string is invisible; a test that reaches a
file through a fixture has no import edge to see; and pytest loads every
``conftest.py`` for the tests under it without any import statement, so those
files have no fan-in at all. A consumer that is **not an import at all** is
not guessed at either: it is declared in :data:`LOAD_SITES`, one row per load
site, and reported as declared -- see that table for why. An
``if TYPE_CHECKING:`` import is a real edge at import time and is kept, and
:meth:`ModuleGraph.typing_only_importers_of` says which importers exist only
for annotations, because a reader deciding what a change reaches needs to know
no runtime consumer exists.

**The prefilter, and the hole it had.** :meth:`ModuleGraph._candidates` skips
files whose text does not contain the imported *module stem*, which every
static import of a module file must contain. It used to compare the literal
basename to ``__init__`` instead, so no package ``__init__.py`` could ever have
an importer: 13 of this repository's 50 had one, read fan-in 0, and ``make
impact`` printed "nothing imports this; a change here cannot reach a consumer"
for them while the same run listed the tests that reach them. The same filter
truncated the closure by 9.2 % of its selections, silently.
**Never reintroduce a name-based filter.** A package has no sound name to
filter on -- ``from .. import book`` names a child, ``from . import CONSTANT``
names nothing -- so packages are scanned in full; for everything else the
prefilter is only an optimisation over ``imports_of`` and is sound because
:func:`_import_name` asks for the stem an import must contain. Anything
narrower loses edges silently and re-opens the false sentence.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from .selector_imports import _module_of

#: Import edges a test may sit behind. 4 = test -> A -> B -> C -> changed
#: file, which is deeper than any real chain in this repository measured so
#: far and still bounded, so the closure cannot select everything.
MAX_TEST_DEPTH = 4

#: Directory names never walked for importers: caches, a virtualenv, a build
#: tree. Not layout -- a checkout cannot opt into scanning `.venv`.
_SKIP = {"__pycache__", ".venv", "node_modules", "dist", "build", ".git", ".cache"}


@dataclass(frozen=True)
class Layout:
    """Where python lives in the checkout this graph is pointed at.

    Two facts about the **checkout**, not about the graph: which directories are
    a `sys.path` root (so a dotted name can be resolved to a file), and which
    top-level directories can hold an importer. They are declared by the
    repository in its own ``harness/harness.toml`` ``[visibility]`` table and
    read by :func:`layout_of`, never written here as constants: a library that
    names a product directory holds an edge with no import statement, which no
    linter and no type checker can see -- the seam
    ``harness/tests/test_seam_paths.py`` polices, and the reason ``scripts/`` sat
    in two tuples of this module until 21 Dec.

    A checkout that declares nothing gets ``Layout()``: no root, no scan, an
    empty graph. That is deliberate. This library has no opinion about a tree it
    was not told about, and inventing one is exactly what the seam forbids.
    """

    #: Directories a module name is resolved against, each written with its
    #: trailing slash (``harness/bin/`` is a root inside ``harness/``), plus
    #: ``""`` for a module at the checkout root.
    path_roots: tuple[str, ...] = ()
    #: Top-level directories whose ``.py`` files are scanned for importers.
    scan_roots: tuple[str, ...] = ()


def layout_of(root: str | Path) -> Layout:
    """The checkout's declared :class:`Layout`, or ``Layout()`` if it declares none.

    ``harness/harness.toml`` is the repository's own config file (``seams.py``
    and ``selector.py``'s seam table already read it), so a checkout's topology
    is data its product owns and this module only reads it. Every failure -- no
    file, no table, malformed TOML, a value that is not a list of strings -- is
    the empty layout rather than an exception: a graph asked about a tree it
    cannot describe answers nothing, and ``harness/tests/test_visibility_impact.py``
    pins this repository's own declaration so deleting it is loud.
    """
    try:
        import tomllib

        raw = (Path(root) / "harness/harness.toml").read_bytes()
        config = tomllib.loads(raw.decode("utf-8"))
    except Exception:
        return Layout()
    table = config.get("visibility")
    if not isinstance(table, dict):
        return Layout()

    def roots(key: str) -> tuple[str, ...]:
        value = table.get(key)
        if not isinstance(value, list):
            return ()
        return tuple(item for item in value if isinstance(item, str))

    return Layout(path_roots=roots("path_roots"), scan_roots=roots("scan_roots"))


@dataclass(frozen=True)
class DataEdge:
    """A file a test opens or launches by path: declared in `[[visibility.data_edges]]`.

    `selector_closure` answers static AST imports only, so a data file a test opens by path
    (`evidence/projection/census.json`) or a python writer it launches (`census.py`) has no
    import edge and `scripts/impact.py` cannot attribute a change to it. The row is **declared**
    in `harness/harness.toml`, the checkout's data like `path_roots`, never inferred: `glob`
    matches the whole repo-relative path (`Path.full_match`, as `LoadSite.glob` does), `tests`
    are the test files that consume the file, and `why` says why the edge is a declaration.
    """

    glob: str
    tests: tuple[str, ...]
    why: str


def data_edges(root: str | Path) -> tuple[DataEdge, ...]:
    """The checkout's `[visibility] data_edges` rows, or `()` when it declares none.

    The same posture as :func:`layout_of`: a missing file, table or malformed row answers empty,
    because this library has no opinion about a tree it was not told about. A malformed or stale
    row in *this* repository is loud in `scripts/tests/test_blind_inventory.py`, which pins it.
    """
    try:
        import tomllib

        raw = (Path(root) / "harness/harness.toml").read_bytes()
        table = tomllib.loads(raw.decode("utf-8"))
    except Exception:
        return ()
    rows = table.get("visibility", {}).get("data_edges", [])
    edges: list[DataEdge] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        glob, tests = row.get("glob"), row.get("tests")
        if not isinstance(glob, str) or not isinstance(tests, list):
            continue
        named = tuple(item for item in tests if isinstance(item, str))
        edges.append(DataEdge(glob=glob, tests=named, why=str(row.get("why", ""))))
    return tuple(edges)


def data_edge_problems(root: str | Path) -> list[str]:
    """Malformed `[[visibility.data_edges]]` rows, one line each -- shape only.

    :func:`data_edges` skips a row it cannot read so the graph never raises on a partial tree; a
    row with `tests = "x.py"` (a string, not a list) therefore selected nothing and said nothing.
    This is the validator beside it: the same read, so :func:`impact.declared_edge_problems` can
    report the shape defect instead of the row vanishing.
    """
    try:
        import tomllib

        raw = (Path(root) / "harness/harness.toml").read_bytes()
        rows = tomllib.loads(raw.decode("utf-8")).get("visibility", {}).get("data_edges", [])
    except Exception:
        return []
    if not isinstance(rows, list):
        return ["visibility.data_edges is not a list of rows"]
    problems: list[str] = []
    for index, row in enumerate(rows, 1):
        label = f"data edge row {index}"
        if not isinstance(row, dict):
            problems.append(f"{label} is not a table")
            continue
        if not isinstance(row.get("glob"), str):
            problems.append(f"{label} has no string glob")
        tests = row.get("tests")
        if not isinstance(tests, list):
            problems.append(f"{label} has no list of tests")
        elif any(not isinstance(item, str) for item in tests):
            problems.append(f"{label} names a test that is not a string")
        if not isinstance(row.get("why"), str):
            problems.append(f"{label} has no string why")
    return problems


def is_declared(rel_file: str, edges: tuple[DataEdge, ...]) -> bool:
    """A path is placed by declaration only when its row names at least one test."""
    return any(edge.tests and edge.glob and Path(rel_file).full_match(edge.glob) for edge in edges)


class LoadSite(NamedTuple):
    """A consumer that is not an import: files that some code opens by path.

    The plugin host walks ``root.iterdir()`` and executes
    ``<folder>/<manifest.id>/__init__.py`` through
    ``importlib.util.spec_from_file_location``. No import statement and no
    path constant names that file, so no ``ast`` walk can see the edge, and
    ``make impact`` printed *"nothing imports this; a change here cannot reach
    a consumer"* for all nine plugin packages -- the one sentence that makes a
    deletion look safe, printed about files a loader executes at boot.

    This graph's contract is **static imports only**, so the site is declared
    here instead of synthesised: the row names the loader, the glob it opens,
    the file the loader itself requires beside the folder, and the line that
    does it, so a reader can check the claim against the loader in one look --
    which an inferred edge could not offer. A declared row is printed as
    declared, never folded into fan-in.
    """

    #: Repo file that opens the path.
    loader: str
    #: The files it opens, matched against the **whole** repo-relative path
    #: (``Path.full_match``, not ``Path.match``: a right-anchored pattern lets
    #: ``plugins/*/*/__init__.py`` claim the fixture packages too).
    glob: str
    #: File that must sit beside the loaded folder, exactly as the loader
    #: requires it -- a directory that matches the glob without one is not a
    #: plugin, and must not be claimed as if it were.
    needs: str
    #: The line in the loader that does it, for the reader.
    where: str


#: Every load site this repository has: one row per (loader, glob). A consumer
#: that is not an import goes here or is invisible, and *invisible* is the
#: sentence this table exists to retire.
LOAD_SITES: tuple[LoadSite, ...] = (
    LoadSite(
        loader="backend/app/plugins/host.py",
        glob="plugins/*/*/__init__.py",
        needs="plugin.toml",
        where="host.py:105 spec_from_file_location",
    ),
    LoadSite(
        loader="backend/app/plugins/host.py",
        glob="backend/tests/fixtures/plugins/*/*/__init__.py",
        needs="plugin.toml",
        where="host.py:105 spec_from_file_location",
    ),
)


def _python_files(root: Path, scan_roots: tuple[str, ...]) -> list[str]:
    """Repo-relative python files under ``scan_roots`` (untracked included).

    Untracked files matter: a dev loop adds a module and imports a changed one
    before the first `git add`, and a closure that only saw the index would
    miss exactly the file being written.
    """
    found: list[str] = []
    for name in scan_roots:
        base = root / name
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            parts = path.relative_to(root).parts
            if any(part in _SKIP for part in parts):
                continue
            found.append(path.relative_to(root).as_posix())
    for path in root.glob("*.py"):  # conftest.py and friends
        found.append(path.relative_to(root).as_posix())
    return sorted(set(found))


def module_file_candidates(module: str, path_roots: tuple[str, ...]) -> list[str]:
    """Repo paths a dotted import name can live at, every sys.path root tried."""
    base = module.replace(".", "/")
    if not base:
        return []
    paths: list[str] = []
    for prefix in path_roots:
        paths.extend((f"{prefix}{base}.py", f"{prefix}{base}/__init__.py"))
    return paths


def _import_name(rel_file: str) -> str:
    """The name an import statement that resolves to ``rel_file`` must contain.

    A module is imported by its own stem. This is the only sound prefilter for
    a module file, and it is still not sound for a package ``__init__.py``:
    importers write ``from .. import sibling`` or ``from . import CONSTANT``,
    which name nothing in the package's own path -- so
    :meth:`ModuleGraph._candidates` does not prefilter those at all.
    """
    return Path(rel_file).stem


def _typing_guarded(tree: ast.AST) -> set[int]:
    """Ids of the AST nodes under an ``if TYPE_CHECKING:`` (or ``typing.``) test."""
    guarded: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        name = test.attr if isinstance(test, ast.Attribute) else getattr(test, "id", "")
        if name != "TYPE_CHECKING":
            continue
        guarded.update(id(child) for child in ast.walk(node))
    return guarded


def imports_split(root: Path, rel_file: str) -> tuple[set[str], set[str]]:
    """(every module the file imports, those imported only for typing).

    The second set is what ``if TYPE_CHECKING:`` contributes and nothing else
    does. It is a real import-time edge -- the AST walk is right to keep it --
    but it is not a runtime consumer, and the two are printed differently.
    """
    try:
        text = (root / rel_file).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return set(), set()
    return imports_from_text(text, rel_file)


def imports_from_text(text: str, rel_file: str) -> tuple[set[str], set[str]]:
    """`imports_split` over text read elsewhere (the base tree, via `git cat-file`)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set(), set()
    module = _module_of(rel_file)
    package = module if rel_file.endswith("__init__.py") else module.rpartition(".")[0]
    parts = [part for part in package.split(".") if part]
    guarded = _typing_guarded(tree)
    all_mods: set[str] = set()
    runtime_mods: set[str] = set()
    typing_mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if len(parts) < node.level - 1:
                    continue
                anchor = parts[: len(parts) - (node.level - 1)]
                name = ".".join(anchor + ([node.module] if node.module else []))
            else:
                name = node.module or ""
            if not name:
                continue
            names = {name} | {f"{name}.{alias.name}" for alias in node.names if alias.name != "*"}
        else:
            continue
        all_mods.update(names)
        if id(node) in guarded:
            typing_mods.update(names)
        else:
            runtime_mods.update(names)
    return all_mods, typing_mods - runtime_mods


def imports_of(root: Path, rel_file: str) -> set[str]:
    """Every module a python file imports (AST, any nesting, relatives resolved).

    ``from package import submodule`` contributes both names. Relative imports
    are resolved against the file's own package -- ``from .sibling import x``
    inside ``a.b.mod`` is ``a.b.sibling`` -- so the graph sees the
    intra-package edges this repository writes for real.
    """
    return imports_split(root, rel_file)[0]


@dataclass
class ReverseClosure:
    """Changed files by depth, and the files that reach them through imports.

    ``by_file[importer] = (changed file, import edges from it)``. The depth a
    *test* sits at is its own distance in this walk -- the test-to-import edge
    is the last one -- so ``reach`` returns the level of the import it binds,
    plus one.
    """

    graph: ModuleGraph
    changed: tuple[str, ...] = ()
    by_file: dict[str, tuple[str, int]] = field(default_factory=dict)
    cap_hit: list[str] = field(default_factory=list)

    def reach(self, rel_file: str) -> tuple[str, int] | None:
        """(changed file, depth) this file's imports reach, or ``None``.

        Depth is the number of import edges from the file to the changed file,
        which is what a reader needs to judge an impact that went through two
        modules. A file that imports a changed file is 1; one that imports a
        file the changed file's package re-exports is 2, and so on.
        """
        changed = set(self.changed)
        best: tuple[str, int] | None = None
        for target in self.graph.files_imported_by(rel_file):
            if target in changed:
                found = (target, 1)
            else:
                known = self.by_file.get(target)
                if known is None:
                    continue
                found = (known[0], known[1] + 1)
            if found[1] > MAX_TEST_DEPTH:
                continue  # beyond the cap: reported, never selected
            if best is None or found[1] < best[1]:
                best = found
        return best

    def depth_to(self, rel_file: str) -> int | None:
        """Edges from the changed file to ``rel_file`` (0 = it is changed)."""
        if rel_file in self.changed:
            return 0
        found = self.by_file.get(rel_file)
        return found[1] if found else None


class ModuleGraph:
    """Static import edges between this repository's files, cached per call.

    ``root`` must be a checkout; nothing here runs git, so an untracked or
    uncommitted module is part of the graph like any other file.
    """

    def __init__(self, root: str | Path, layout: Layout | None = None) -> None:
        self.root = Path(root)
        # Read from the checkout, never assumed: the caller may hand one in (a
        # test of the layout itself), and a checkout that declares nothing gets
        # an empty graph rather than this library's guess about its directories.
        self.layout = layout if layout is not None else layout_of(self.root)
        self._files: list[str] | None = None
        self._imports: dict[str, tuple[set[str], set[str]]] = {}
        self._edges: dict[str, set[str]] = {}
        self._typing_edges: dict[str, set[str]] = {}
        self._mentioning: dict[str, list[str]] = {}
        self._texts: dict[str, str] = {}

    def files(self) -> list[str]:
        if self._files is None:
            self._files = _python_files(self.root, self.layout.scan_roots)
        return self._files

    def _split_imports(self, rel_file: str) -> tuple[set[str], set[str]]:
        cached = self._imports.get(rel_file)
        if cached is None:
            cached = imports_split(self.root, rel_file)
            self._imports[rel_file] = cached
        return cached

    def imports_of_file(self, rel_file: str) -> set[str]:
        """Parsed imports of one repo file (memoised per graph)."""
        return self._split_imports(rel_file)[0]

    def typing_only_imports_of_file(self, rel_file: str) -> set[str]:
        """Names imported only under ``if TYPE_CHECKING:`` (memoised)."""
        return self._split_imports(rel_file)[1]

    def _package_ancestors(self, rel_file: str) -> list[str]:
        """The package ``__init__.py`` files that loading ``rel_file`` executes.

        ``from app.schemas.editions import FacetView`` names a module, never the
        package -- but python runs ``app/schemas/__init__.py`` (and every
        package above it) first, so those files have a consumer while their own
        names appear in no import statement. Resolving only the names it was
        given lost that edge and two first-party packages read fan-in 0, with
        ``make impact`` printing "nothing imports this; a change here cannot
        reach a consumer" above ``tests 0``. The repo is a namespace tree, so a
        level without an ``__init__.py`` is skipped rather than ending the walk.
        """
        known = set(self.files())
        found: list[str] = []
        parent = Path(rel_file).parent
        while str(parent) not in (".", ""):
            init = f"{parent.as_posix()}/__init__.py"
            if init in known and init != rel_file:
                found.append(init)
            parent = parent.parent
        return found

    def _roots_for(self, rel_file: str) -> tuple[str, ...]:
        """The declared sys.path roots, plus the importing file's own directory.

        The second half is python's rule, not this library's opinion about a tree: a script is
        started with its own directory as ``sys.path[0]``, and pytest's default import mode
        prepends a test file's directory for the same reason. So a test's
        ``sys.path.insert(0, str(HERE)); from helper import x`` names a **sibling module**, and no
        declared ``path_root`` has to contain it -- which is why
        ``harness/tests/impact_fixture.py`` read "nothing imports this; a change here cannot reach
        a consumer" while two test modules imported it and a change there reddened eight tests.

        Only a bare name can resolve this way (a dotted one keeps its own base), so the declared
        roots stay the answer for every product import.
        """
        here = Path(rel_file).parent.as_posix()
        return self.layout.path_roots + (("",) if here in ("", ".") else (f"{here}/",))

    def _resolve(self, rel_file: str, typing_only: bool) -> set[str]:
        """Repo files the named imports resolve to: one file's edges, by file."""
        cache = self._typing_edges if typing_only else self._edges
        cached = cache.get(rel_file)
        if cached is None:
            names = (
                self.typing_only_imports_of_file(rel_file)
                if typing_only
                else self.imports_of_file(rel_file)
            )
            known = set(self.files())
            cached = {
                candidate
                for name in names
                for candidate in module_file_candidates(name, self._roots_for(rel_file))
                if candidate in known
            }
            if not typing_only:
                # An import of `p.q.r` executes `p/q/__init__.py` too. Runtime
                # edges only: under `if TYPE_CHECKING:` nothing executes.
                cached |= {
                    ancestor for target in cached for ancestor in self._package_ancestors(target)
                }
            cache[rel_file] = cached
        return cached

    def files_imported_by(self, rel_file: str) -> set[str]:
        """The repo files one file's imports resolve to: its edges, by file."""
        return self._resolve(rel_file, typing_only=False)

    def typing_only_files_imported_by(self, rel_file: str) -> set[str]:
        """The repo files one file imports only for annotations."""
        return self._resolve(rel_file, typing_only=True)

    def _text(self, rel: str) -> str:
        """One file's text, read once per graph (a closure makes many passes)."""
        cached = self._texts.get(rel)
        if cached is None:
            try:
                cached = (self.root / rel).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                cached = ""
            self._texts[rel] = cached
        return cached

    def _files_mentioning(self, name: str) -> list[str]:
        """Files whose text contains ``name``: the cheap half of an import scan."""
        cached = self._mentioning.get(name)
        if cached is not None:
            return cached
        found = [rel for rel in self.files() if name in self._text(rel)]
        self._mentioning[name] = found
        return found

    def _candidates(self, rel_file: str) -> list[str]:
        """Files whose text could name an import of ``rel_file``.

        This is the prefilter, and it is where the false sentence lived: it
        compared ``Path(rel_file).name`` to ``__init__`` for every package
        ``__init__.py``, so no file was ever a candidate and 13 of this
        repository's 50 packages reported "nothing imports this". A package
        also has **no** sound name to prefilter on -- ``from .. import book``
        names a child, ``from . import CONSTANT`` names nothing in the tree --
        so packages are scanned in full. The per-file memo makes that a
        one-off: each file is parsed at most once per graph, which is cheaper
        than one wrong "safe to delete".
        """
        if Path(rel_file).name == "__init__.py":
            return self.files()
        return self._files_mentioning(_import_name(rel_file))

    def _importers(self, rel_file: str, typing_only: bool) -> list[str]:
        """Files whose imports (or typing-only imports) resolve to ``rel_file``."""
        edges_of = self.typing_only_files_imported_by if typing_only else self.files_imported_by
        found = {
            candidate
            for candidate in self._candidates(rel_file)
            if candidate != rel_file and rel_file in edges_of(candidate)
        }
        return sorted(found)

    def importers_of(self, rel_file: str) -> list[str]:
        """Files whose own imports resolve to ``rel_file``, one edge away."""
        return self._importers(rel_file, typing_only=False)

    def typing_only_importers_of(self, rel_file: str) -> list[str]:
        """Importers that reach ``rel_file`` only for annotations, never at runtime."""
        return self._importers(rel_file, typing_only=True)

    def fan_in(self, rel_file: str) -> list[str]:
        """What imports this file, one hop (the question before a deletion)."""
        return self.importers_of(rel_file)

    def importers_naming(self, rel_file: str) -> list[str]:
        """Files whose import statements name ``rel_file``, whether or not it still exists.

        A deletion is the one case the edge walk cannot answer: ``_resolve`` keeps only candidates
        that are in the tree, so a file that is *gone* has no importer and a removal read as "the
        whole suite, I cannot attribute". The edge a removal breaks is still in the text
        (``from app.comp.deep.b import c_1`` names ``b``), so this reads the statements and matches
        them against the path the file would have had -- which is exactly the set of files that are
        now broken, and the tests that reach them are the selection.
        """
        found: list[str] = []
        for candidate in self._candidates(rel_file):
            if candidate == rel_file:
                continue
            roots = self._roots_for(candidate)
            names = self.imports_of_file(candidate) | self.typing_only_imports_of_file(candidate)
            if any(rel_file in module_file_candidates(name, roots) for name in names):
                found.append(candidate)
        return sorted(found)

    def fan_out(self, rel_file: str) -> list[str]:
        """What this file imports, one hop (empty for an unknown file)."""
        return sorted(self.files_imported_by(rel_file))

    def declared_load_sites(self, rel_file: str) -> list[tuple[LoadSite, bool]]:
        """Declared load sites covering ``rel_file``, and whether the loader exists.

        Answers nothing about imports: a plugin package has no importer **and**
        a real consumer, and both are true at once, which is why the two are
        printed on separate lines. A row whose glob is a layout only counts
        when the loader's own precondition is there (``needs``), so a stray
        directory is not claimed; and the loader is checked against *this*
        tree, because a declaration whose loader is gone must not keep
        claiming a consumer.
        """
        found: list[tuple[LoadSite, bool]] = []
        parents = Path(rel_file).parents
        for site in LOAD_SITES:
            if not Path(rel_file).full_match(site.glob):
                continue
            folder = parents[1] if len(parents) > 1 else Path()
            if not (self.root / folder / site.needs).is_file():
                continue
            found.append((site, (self.root / site.loader).is_file()))
        return found

    def reverse_closure(self, changed_files: list[str] | tuple[str, ...]) -> ReverseClosure:
        """Everything that reaches ``changed_files`` through imports, depth-capped."""
        changed = tuple(sorted({path for path in changed_files if path.endswith(".py")}))
        closure = ReverseClosure(graph=self, changed=changed)
        if not changed:
            return closure
        seen: dict[str, int] = dict.fromkeys(changed, 0)
        # (file, the changed file it descends from); one level per pass, so
        # the depth is the pass number and nothing needs recomputing.
        frontier = [(path, path) for path in changed]
        edges = 0
        while frontier and edges < MAX_TEST_DEPTH:
            level: list[tuple[str, str]] = []
            for path, origin in frontier:
                for importer in self.importers_of(path):
                    if importer in seen:
                        continue
                    seen[importer] = edges + 1
                    closure.by_file[importer] = (origin, edges + 1)
                    level.append((importer, origin))
            edges += 1
            frontier = level
        # The cap was hit when a file at the deepest recorded level still has
        # importers: those sit one edge further than the cap allows, so naming
        # them is the difference between a bounded answer and "everything",
        # and a reader has to be able to see which it got.
        if edges >= MAX_TEST_DEPTH:
            for path, _origin in frontier:
                closure.cap_hit.extend(
                    importer for importer in self.importers_of(path) if importer not in seen
                )
        closure.cap_hit = sorted(set(closure.cap_hit))
        return closure
