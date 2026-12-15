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
``importlib.import_module`` or a string is invisible, and a test that reaches a
file through a fixture has no import edge to see. The importers scan prefilters
on the file's basename: every static import statement that names it contains
that name (absolute, ``from .name`` or ``from . import name``), so the prefilter
cannot lose an edge the AST walk would have found -- it only saves parsing the
files that cannot have one.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

from .selector_imports import _module_of

#: Import edges a test may sit behind. 4 = test -> A -> B -> C -> changed
#: file, which is deeper than any real chain in this repository measured so
#: far and still bounded, so the closure cannot select everything.
MAX_TEST_DEPTH = 4

#: Directories that are a `sys.path` root in this repository: `backend/` and
#: `harness/bin/` for the app and the tool, `scripts/` because scripts import
#: each other by bare name, `harness/` for `harness.core.*`, `plugins/` for a
#: plugin installed by path, and `""` for a top-level module.
_PATH_ROOTS = ("backend/", "harness/bin/", "harness/", "scripts/", "plugins/", "")

#: Python roots scanned for importers. `frontend/` has no python module that
#: can import a backend module, and `.venv` must never be walked.
_SCAN_ROOTS = ("backend", "harness", "scripts", "plugins")
_SKIP = {"__pycache__", ".venv", "node_modules", "dist", "build", ".git", ".cache"}


def _python_files(root: Path) -> list[str]:
    """Repo-relative python files under the source roots (untracked included).

    Untracked files matter: a dev loop adds a module and imports a changed one
    before the first `git add`, and a closure that only saw the index would
    miss exactly the file being written.
    """
    found: list[str] = []
    for name in _SCAN_ROOTS:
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


def module_file_candidates(module: str) -> list[str]:
    """Repo paths a dotted import name can live at, every sys.path root tried."""
    base = module.replace(".", "/")
    if not base:
        return []
    paths: list[str] = []
    for prefix in _PATH_ROOTS:
        paths.extend((f"{prefix}{base}.py", f"{prefix}{base}/__init__.py"))
    return paths


def imports_of(root: Path, rel_file: str) -> set[str]:
    """Every module a python file imports (AST, any nesting, relatives resolved).

    ``from package import submodule`` contributes both names. Relative imports
    are resolved against the file's own package -- ``from .sibling import x``
    inside ``a.b.mod`` is ``a.b.sibling`` -- so the graph sees the
    intra-package edges this repository writes for real.
    """
    try:
        tree = ast.parse((root / rel_file).read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return set()
    module = _module_of(rel_file)
    package = module if rel_file.endswith("__init__.py") else module.rpartition(".")[0]
    parts = [part for part in package.split(".") if part]
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(alias.name for alias in node.names)
            continue
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level:
            if len(parts) < node.level - 1:
                continue
            anchor = parts[: len(parts) - (node.level - 1)]
            name = ".".join(anchor + ([node.module] if node.module else []))
        else:
            name = node.module or ""
        if not name:
            continue
        mods.add(name)
        mods.update(f"{name}.{alias.name}" for alias in node.names if alias.name != "*")
    return mods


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

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self._files: list[str] | None = None
        self._imports: dict[str, set[str]] = {}
        self._edges: dict[str, set[str]] = {}
        self._mentioning: dict[str, list[str]] = {}
        self._texts: dict[str, str] = {}

    def files(self) -> list[str]:
        if self._files is None:
            self._files = _python_files(self.root)
        return self._files

    def imports_of_file(self, rel_file: str) -> set[str]:
        """Parsed imports of one repo file (memoised per graph)."""
        cached = self._imports.get(rel_file)
        if cached is None:
            cached = imports_of(self.root, rel_file)
            self._imports[rel_file] = cached
        return cached

    def files_imported_by(self, rel_file: str) -> set[str]:
        """The repo files one file's imports resolve to: its edges, by file."""
        cached = self._edges.get(rel_file)
        if cached is None:
            known = set(self.files())
            cached = {
                candidate
                for name in self.imports_of_file(rel_file)
                for candidate in module_file_candidates(name)
                if candidate in known
            }
            self._edges[rel_file] = cached
        return cached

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

    def importers_of(self, rel_file: str) -> list[str]:
        """Files whose own imports resolve to ``rel_file``, one edge away."""
        importers = {
            candidate
            for candidate in self._files_mentioning(Path(rel_file).name.removesuffix(".py"))
            if candidate != rel_file and rel_file in self.files_imported_by(candidate)
        }
        return sorted(importers)

    def fan_in(self, rel_file: str) -> list[str]:
        """What imports this file, one hop (the question before a deletion)."""
        return self.importers_of(rel_file)

    def fan_out(self, rel_file: str) -> list[str]:
        """What this file imports, one hop (empty for an unknown file)."""
        return sorted(self.files_imported_by(rel_file))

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
