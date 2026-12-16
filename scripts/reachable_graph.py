"""The machine behind `scripts/reachable.py`: the universe, the edges, the roots.

Split at the 700-line budget along the seam the budget asks for: this module answers *what names
what* and decides nothing about it. It knows no states, no pins, no exit code -- `reachable.py` owns
those -- so a test can hand it a scratch tree and read the graph on its own.

Three decisions live here, and each is a place a reachability pass can lie:

* **the universe** is `scripts/**` and `harness/**` minus `tests/`. A test is never judged, because
  it is not a candidate for deletion; it is still a *source*, because a gate runs pytest and a test
  that imports a module has invoked it. `backend/tests/` is a source for the same reason, and a
  file that never spells `scripts` or `harness` is dropped before the AST -- the prefilter can hide
  a live module from the guard and can never bless a dead one.
* **an edge** is an AST import or a string in a launcher's argument list. A docstring, a comment, a
  message string, a `Path("...")` and a `scripts/size_budgets.json` key are none of those: each is
  how a dead module gets blessed, and the bless is invisible afterwards.
* **a root** is a command something runs: a declared gate's recipe (`scripts/explain_gates.py`), a
  non-comment line of a `.github/workflows/` file, and `make selftest`'s `harness/selftest.toml`
  rows -- the last two through `scripts/explain_queue.derived_invokers`, the tree's one answer.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import makefile_census  # pyrefly: ignore[missing-import]  # the owner of make's grammar

ROOT = Path(__file__).resolve().parents[1]
#: The two directories whose modules are judged, and the one directory name that is never judged.
SCANNED = ("scripts", "harness")
TESTS = "tests"
#: The three states. Named here because every table below is keyed by one of them.
LIVE, MANUAL, ORPHAN = "live", "manual", "orphan"
PINS = ROOT / "scripts" / "reachable_pins.json"
#: `scripts/tests/` run *because* a gate runs pytest, so making them live would bless every fixture
#: helper they happen to import.
#: The callables whose arguments are a command line. A string near one of these is an invocation;
#: a string anywhere else is a message, and a message is what a retired script leaves behind.
LAUNCHERS = frozenset(
    {
        "Popen",
        "call",
        "check_call",
        "check_output",
        "execv",
        "execve",
        "execvp",
        "execvpe",
        "run",
        "spawnl",
        "spawnv",
        "spawnvp",
        "system",
    }
)
#: A module path as the tree spells one: `scripts/edition_reel/loop.py`.
MODULE_PATH = re.compile(r"\b((?:scripts|harness)/[A-Za-z0-9_/]+\.py)\b")
#: A make invocation inside a recipe: `$(MAKE) verify-fast`, `$(MK) card`, `make lanes`.
MAKE_CALL = re.compile(r"(?:\$\((?:MAKE|MK)\)|\bmake)\s+([A-Za-z0-9_.-]+)")
#: A recipe line: tab-led and not a commented-out one -- the census's rule, for its reason.
RECIPE_LINE = re.compile(r"^\t(?!\s*#)")
#: What a name must look like to be a module we could resolve: dotted, and not a filename.
DOTTED = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")


# --- the universe -------------------------------------------------------------------------


def modules(root: Path | None = None, *, tests: bool = False) -> dict[str, Path]:
    """Every module this tool judges, keyed by its repo-relative path.

    `tests=True` widens to the test files themselves, and that is deliberate: a test imports the
    module it exercises, and a gate runs the test, so the import is an invocation. The files stay
    out of the *universe* (they are not candidates for deletion) while their edges still count --
    otherwise every helper that only a test imports reads as an orphan, which is the false death
    that makes a deletion queue worthless.
    """
    base = root if root is not None else ROOT
    found: dict[str, Path] = {}
    for top in SCANNED:
        for path in sorted((base / top).rglob("*.py")):
            rel = path.relative_to(base)
            if "__pycache__" in rel.parts:
                continue
            if not tests and TESTS in rel.parts:
                continue
            found[rel.as_posix()] = path
    return found


def test_files(root: Path | None = None) -> dict[str, Path]:
    """Every test module under a `tests/` directory that could hold an edge into the universe.

    A file that never spells `scripts` or `harness`, not even in a comment, cannot import or run
    one, so it is skipped before the AST: 611 files in `backend/tests` are most of this pass's cost
    and none of its answer. The prefilter only ever *drops* a source, so it can hide a live module
    from the guard and can never bless a dead one.
    """
    base = root if root is not None else ROOT
    found: dict[str, Path] = {}
    for top in ("scripts", "harness", "backend"):
        for directory in sorted((base / top).rglob(TESTS)):
            if not directory.is_dir() or "__pycache__" in directory.parts:
                continue
            for path in sorted(directory.rglob("*.py")):
                text = path.read_text(encoding="utf-8", errors="ignore")
                if "scripts" in text or "harness" in text:
                    found[path.relative_to(base).as_posix()] = path
    return found


def path_roots(root: Path | None = None) -> tuple[str, ...]:
    """The `sys.path` roots, from `harness/harness.toml` -- the owner of that fact, not a copy.

    A second hand-written list here would answer "what does `import x` mean" differently from
    `make impact` and the visibility lake, and the disagreement would show up as a module this tool
    calls orphan and that gate calls live.
    """
    base = root if root is not None else ROOT
    text = (base / "harness" / "harness.toml").read_text()
    roots: list[str] = list(tomllib.loads(text)["visibility"]["path_roots"])
    return tuple(r.rstrip("/") for r in roots)


class Name:
    """Dotted-name resolution: one table, built once, so `import harness.core.proc` means a file.

    Two tables, because a bare `import` means two different things here and both are real. The
    `sys.path` roots from `harness/harness.toml` answer `from harness.core import proc`; the
    importer's **own directory** answers `from compose_days import engine_key`, which is how a
    script run as a file resolves its siblings -- `scripts/edition_reel/loop.py` is started that
    way by `make reel-loop`, and 13 modules of that directory are imported by nothing else. Scoping
    that second table to the directory is what keeps it from blessing an identical basename in
    another directory.
    """

    def __init__(self, paths: Iterable[str], roots: Iterable[str]) -> None:
        self.roots = tuple(roots)
        self.paths = frozenset(paths)
        self.by_name: dict[str, set[str]] = {}
        self.by_dir: dict[str, dict[str, set[str]]] = {}
        for rel in self.paths:
            for name in names_of(rel, self.roots):
                self.by_name.setdefault(name, set()).add(rel)
            directory = rel.rsplit("/", 1)[0]
            local = self.by_dir.setdefault(directory, {})
            for name in names_of(rel, (directory,)):
                local.setdefault(name, set()).add(rel)

    def resolve(self, dotted: str, near: str | None = None) -> set[str]:
        """The module(s) a dotted name denotes. Ambiguity is a fact about the tree, not a choice."""
        found = set(self.by_name.get(dotted, set()))
        if near is not None:
            parts = near.split("/")[:-1]
            for index in range(len(parts), 0, -1):
                found |= self.by_dir.get("/".join(parts[:index]), {}).get(dotted, set())
        return found

    def dotted(self, rel: str) -> str:
        """The module's own name, by the most specific root -- the one its siblings import it by."""
        for root in sorted(self.roots, key=len, reverse=True):
            for name in names_of(rel, (root,)):
                return name
        for name in names_of(rel, (rel.rsplit("/", 1)[0],)):
            return name
        raise KeyError(rel)


def names_of(rel: str, roots: Iterable[str]) -> Iterator[str]:
    """Every dotted name a module answers to, one per `sys.path` root above it."""
    for root in roots:
        if root and not rel.startswith(f"{root}/"):
            continue
        stem = rel[len(root) + 1 :] if root else rel
        if not stem.endswith(".py"):
            continue
        parts = stem[: -len(".py")].split("/")
        if parts and parts[0] == "__init__":
            continue
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if parts:
            yield ".".join(parts)


# --- edges ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Edge:
    """One reason module `dst` is reachable from `src`. `kind` is what the report prints."""

    src: str
    dst: str
    kind: str


def _launcher(node: ast.Call) -> bool:
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
    return str(name) in LAUNCHERS


def _argv_strings(call: ast.Call) -> Iterator[str]:
    """Every string constant in a launcher's arguments, at any depth (a list, a tuple, a join)."""
    for arg in [*call.args, *(kw.value for kw in call.keywords)]:
        for node in ast.walk(arg):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield node.value


def _imports(tree: ast.AST, rel: str, names: Name) -> Iterator[str]:
    """The modules one file imports: absolute and relative `import`/`from ... import` statements."""
    own = names.dotted(rel)
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found |= names.resolve(alias.name, rel)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute_module(node, own, package_file=rel.endswith("/__init__.py"))
            if base is None:
                continue
            resolved: set[str] = set()
            for alias in node.names:
                # `from pkg import name` is a module import only when `pkg.name` IS a module: the
                # same statement imports a function far more often, and guessing invents edges.
                dotted = f"{base}.{alias.name}" if base else alias.name
                resolved |= names.resolve(dotted, rel)
            # A function imported from a module (`from seams import cmd_check`) makes the *module*
            # live -- the importer executes it. Without this line the only evidence was the name.
            found |= resolved or names.resolve(base, rel)
    yield from sorted(found)


def _absolute_module(node: ast.ImportFrom, own: str, *, package_file: bool) -> str | None:
    """`node`'s module as a dotted absolute name; `None` when a relative import climbs out.

    `own` is the file's own name, which for an `__init__.py` *is* its package: `from .budget import
    X` inside `reports_sql/__init__.py` means `reports_sql.budget`, and reading it as a sibling of
    the package put six real report modules in the deletion queue.
    """
    if not node.level:
        return node.module or ""
    package = own if package_file else own.rsplit(".", 1)[0]
    for _ in range(node.level - 1):
        if "." not in package:
            package = ""
            break
        package = package.rsplit(".", 1)[0]
    if not node.module:
        return package
    return f"{package}.{node.module}" if package else node.module


def code_edges(rel: str, source: str, names: Name) -> Iterator[Edge]:
    """The edges out of one module: its imports, then the command lines it builds.

    The AST is parsed once and never executed: a module that is not imported by anything is still
    importable, and something that only runs at import time is not a fact this tool may rely on.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:  # pragma: no cover - a tree that does not parse fails pyrefly first
        return
    seen: set[tuple[str, str]] = set()
    for dst in _imports(tree, rel, names):
        if dst != rel and (dst, "import") not in seen:
            seen.add((dst, "import"))
            yield Edge(rel, dst, "import")
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not _launcher(node):
            continue
        for text in _argv_strings(node):
            for dst in _strings_to_modules(text, names):
                if dst != rel and (dst, "argv") not in seen:
                    seen.add((dst, "argv"))
                    yield Edge(rel, dst, "argv")


def _strings_to_modules(text: str, names: Name) -> set[str]:
    """The modules a string denotes: a path into the tree, or a dotted name that resolves."""
    found: set[str] = set()
    for hit in MODULE_PATH.findall(text):
        if hit in names.paths:
            found.add(hit)
    if not found and " " not in text and DOTTED.match(text):
        found = set(names.resolve(text))
    return found


# --- roots ---------------------------------------------------------------------------------


@dataclass
class Roots:
    """What a gate, CI job or nightly job runs: the anchor every `live` verdict hangs from."""

    modules: dict[str, str] = field(default_factory=dict)  # module path -> the root that names it
    targets: set[str] = field(default_factory=set)


def makefile_recipes(text: str) -> dict[str, list[str]]:
    """Every target's recipe lines, keyed by target: the Makefile as the shell will see it.

    The *grammar* is not re-derived here. `makefile_census` is the owner of "what is a target and
    what is a recipe line" for this repository, and its two regexes are the whole of it: a second
    parser would disagree with `make explain` on the day make's conditional blocks move, and the
    disagreement would surface as a module this tool calls orphan and the census calls a recipe.
    """
    recipes: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        if RECIPE_LINE.match(line) and current:
            recipes[current].append(line)
            continue
        if current and makefile_census._DIRECTIVE.match(line):
            continue  # a conditional or a comment inside a rule: the recipe continues
        current = None
        match = makefile_census._RULE.match(line)
        if not match:
            continue
        current = match.group(1)
        recipes.setdefault(current, [])
    return recipes


def ci_lines(root: Path) -> list[tuple[str, str]]:
    """Every non-comment line of every workflow, with its file: a comment is prose, never a run."""
    lines: list[tuple[str, str]] = []
    base = root / ".github" / "workflows"
    for path in sorted(base.glob("*.y*ml")) if base.is_dir() else ():
        for line in path.read_text().splitlines():
            stripped = line.lstrip()
            if stripped.startswith("#"):
                continue
            lines.append((f".github/workflows/{path.name}", line))
    return lines


def gate_targets(root: Path) -> set[str]:
    """The targets `scripts/explain_gates.py` declares a gate -- the owner of that classification.

    A gate's `id` is the command's own name, so the row is a target only when the Makefile defines
    one: nine rows are CI job ids (`ci-audit`, `ci-zizmor`) and a few are prep steps, and treating
    those as targets would invent roots nothing can run.
    """
    if root.resolve() != ROOT:  # a scratch tree in a test has no gate table of its own
        return set()
    sys.path.insert(0, str(ROOT / "scripts"))
    import explain_gates  # pyrefly: ignore[missing-import]  # a gate's recipe is a root

    return {gate.id for gate in explain_gates.GATES}


def roots_of(
    root: Path | None = None,
    names: Name | None = None,
    entry_targets: Iterable[str] | None = None,
) -> Roots:
    """The root set: CI and nightly steps, then every gate's recipe, closed over `make`.

    `entry_targets` is what a gate or a job runs, and it defaults to this tree's answer. A test
    hands in its own, because a scratch tree has no gate table: the *same* module has to be able to
    come back `live` on a tree where a gate's recipe runs it and `manual` where a person's does,
    and that difference is the whole guard.
    """
    base = root if root is not None else ROOT
    table = names if names is not None else Name(modules(base), path_roots(base))
    recipes = makefile_recipes((base / "Makefile").read_text())
    roots = Roots()
    # `make selftest` executes every `[[instrument]]` row, and the gate table names the rest. A
    # target neither list names is not a root: that is exactly the `manual` state. The instrument
    # and workflow half is read from `explain_queue.derived_invokers`, the tree's one answer to
    # "which targets does something actually run" -- a second reading here is a second truth.
    entries = sorted(_entry_targets(base) if entry_targets is None else entry_targets)
    wanted: list[str] = [target for target in entries if target in recipes]
    for label, line in ci_lines(base):
        roots.targets |= set(MAKE_CALL.findall(line))
        for hit in MODULE_PATH.findall(line):
            if hit in table.paths:
                roots.modules[hit] = label
        for dotted in _dotted_from_line(line, table):
            roots.modules[dotted] = label
    while wanted:
        target = wanted.pop()
        if target in roots.targets:
            continue
        roots.targets.add(target)
        for line in recipes.get(target, ()):
            wanted.extend(MAKE_CALL.findall(line))
            for hit in MODULE_PATH.findall(line):
                if hit in table.paths:
                    roots.modules.setdefault(hit, f"make {target}")
            for dotted in _dotted_from_line(line, table):
                if dotted in recipes:
                    wanted.append(dotted)
    return roots


def _entry_targets(root: Path) -> set[str]:
    """What a gate or a job runs: the declared gates, `make selftest`, and its instruments."""
    if root.resolve() != ROOT:  # a scratch tree has no gate table or registry of its own
        return set()
    sys.path.insert(0, str(ROOT / "scripts"))
    from explain_queue import derived_invokers  # pyrefly: ignore[missing-import]

    return derived_invokers() | gate_targets(root) | {"selftest"}


def _dotted_from_line(line: str, names: Name) -> set[str]:
    """`-m pkg.mod` style entry points on a command line -- how `python -m app.worker` starts."""
    found: set[str] = set()
    for match in re.finditer(r"-m\s+([A-Za-z_][A-Za-z0-9_.]*)", line):
        found |= names.resolve(match.group(1))
        # `python -m pkg` runs `pkg/__main__.py`: the dotted name alone resolves to no file.
        found |= names.resolve(f"{match.group(1)}.__main__")
    return found


def closure(seed: dict[str, str], *, edges: dict[str, list[Edge]], names: Name) -> dict[str, str]:
    """Everything the seed reaches, as `module -> the reason a reader can check`.

    A package's `__init__.py` is reached whenever a module inside it is: importing
    `harness.core.proc` executes two `__init__` files, so reporting those as unreached would be a
    false death in the one state that is a candidate for deletion.
    """
    live: dict[str, str] = dict(seed)
    queue = list(live)
    while queue:
        src = queue.pop()
        reasons = [(edge.dst, f"{edge.kind} from {src}") for edge in edges.get(src, ())]
        reasons += [(package, f"package of {src}") for package in _package_of(src)]
        for dst, reason in reasons:
            if dst in names.paths and dst not in live:
                live[dst] = reason
                queue.append(dst)
    return live


def _package_of(rel: str) -> list[str]:
    """The `__init__.py` of every package `rel` sits inside, innermost first."""
    parts = rel.split("/")[:-1]
    return ["/".join([*parts[: index + 1], "__init__.py"]) for index in range(len(parts))]


def named_by_targets(root: Path | None = None, names: Name | None = None) -> dict[str, str]:
    """Every module a make target or a registry row names directly: the seeds of `manual`.

    All targets, not only the ones no gate runs: the two closures are computed apart, and a module
    a gate's own recipe names is live by the root set anyway. Three things count and one does not.
    A non-comment recipe line counts, and so does a `*.sh` that line runs -- `make setup` runs
    `bash scripts/setup.sh`, which runs `scripts/setup.py`, and each hop is a real invocation. A
    `harness/selftest.toml` row counts, because `make selftest` executes it. A key in
    `scripts/size_budgets.json` does not: a size budget is a *fact about a file*, and treating it as
    an invoker would make every module with a ceiling look needed -- the mention-as-edge trap
    wearing a registry's clothes.
    """
    base = root if root is not None else ROOT
    table = names if names is not None else Name(modules(base), path_roots(base))
    recipes = makefile_recipes((base / "Makefile").read_text())
    found: dict[str, str] = {}
    for target, lines in recipes.items():
        for line in lines:
            for hit in MODULE_PATH.findall(line):
                if hit in table.paths:
                    found.setdefault(hit, f"`make {target}`")
            for dotted in _dotted_from_line(line, table):
                found.setdefault(dotted, f"`make {target}`")
            found |= _shell_named(base, line, table, target)
    registry = base / "harness" / "selftest.toml"
    if registry.is_file():
        for row in tomllib.loads(registry.read_text()).get("instrument", []):
            entry = str(row.get("entry", ""))
            if entry in table.paths:
                found.setdefault(entry, f"`harness/selftest.toml` row for `{row.get('command')}`")
    return found


def _shell_named(base: Path, line: str, names: Name, target: str) -> dict[str, str]:
    """The modules a recipe's shell script names: one hop, because a wrapper is still an invoker."""
    found: dict[str, str] = {}
    for match in re.finditer(r"\b((?:scripts|harness)/[A-Za-z0-9_/]+\.sh)\b", line):
        script = base / match.group(1)
        if not script.is_file():
            continue
        for hit in MODULE_PATH.findall(script.read_text(encoding="utf-8", errors="ignore")):
            if hit in names.paths:
                found.setdefault(hit, f"`make {target}` via `{match.group(1)}`")
    return found
