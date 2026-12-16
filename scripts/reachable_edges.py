"""The edges of the reachability graph: what counts as one invocation of a module.

Split from `reachable_graph.py` when that module reached 696 of its 700 lines, along the seam the
budget asks for: this file answers *is this an invocation, and of what*, and holds the two rules a
mention pass cannot see.

* **A launcher is identified by its origin, never by its name.** `subprocess`'s starters and every
  entry `harness/core/proc.py` exports, under whatever alias a caller imported them as. A hardcoded
  name list is a guess about a file's imports, and it put `scripts/pytest_counts.py` in a deletion
  queue behind `proc_run([...])` and `RUNNER = ("uv", "run", "python", "scripts/pytest_counts.py")`.
* **A path built from parts is still a path.** `SCRIPT = REPO / "scripts" / "x.py"` passed to
  `subprocess.run` is the same invocation as spelling it inline; a module-level constant a launcher
  passes is read, and one no launcher passes is not.

What is *not* an edge: a docstring, a comment, a message string, a `Path("...")` that no command
line carries, and a key in `scripts/size_budgets.json`.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass

from reachable_graph import DOTTED, MODULE_PATH, Name

SUBPROCESS_LAUNCHERS = frozenset(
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
#: The one wrapper this tree runs children through (`harness/core/proc.py`): every entry point it
#: exports is a launcher, whatever a caller aliases it to. Read from the module instead of copied
#: here, so a second primitive added there is an edge the day it lands. A hardcoded name set is how
#: `from harness.core.proc import run as proc_run` hid `scripts/pytest_counts.py` behind a literal
#: that was sitting in an argv the whole time.
PROC_LAUNCHERS = frozenset({"run"})
#: A `subprocess` import that reaches a starter: `import subprocess as sp` binds `sp`; this is the
#: attribute name it must then be called by, and `from subprocess import run` binds the starter.
LAUNCHER_ORIGINS = {"subprocess": SUBPROCESS_LAUNCHERS, "harness.core.proc": PROC_LAUNCHERS}
#: A make invocation inside a recipe: `$(MAKE) verify-fast`, `$(MK) card`, `make lanes`.
MAKE_CALL = re.compile(r"(?:\$\((?:MAKE|MK)\)|\bmake)\s+([A-Za-z0-9_.-]+)")
#: A recipe line: tab-led and not a commented-out one -- the census's rule, for its reason.
RECIPE_LINE = re.compile(r"^\t(?!\s*#)")
# --- edges ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Edge:
    """One reason module `dst` is reachable from `src`. `kind` is what the report prints."""

    src: str
    dst: str
    kind: str


def _launchers_of(tree: ast.AST) -> set[str]:
    """The local names in one file that denote a process launcher, aliases followed.

    `from harness.core.proc import run as proc_run` makes `proc_run` a launcher here, and
    `from subprocess import check_output as co` makes `co` one; `import subprocess as sp` is the
    attribute form and is handled by `_launcher` through `_modules_of`. The question is what the
    name *is*, never what it is spelled: a name list is a guess about a file's imports.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level:
            origin = node.module or ""
            allowed = LAUNCHER_ORIGINS.get(origin)
            if allowed is None:
                continue
            for alias in node.names:
                if alias.name in allowed:
                    names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                # `import subprocess as sp` -> `sp`, which `_launcher` checks against the origin.
                if alias.name in LAUNCHER_ORIGINS:
                    names.add(alias.asname or alias.name)
    return names


def _module_aliases(tree: ast.AST) -> dict[str, str]:
    """Local name -> dotted origin module, for the two prefixes a launcher can come through."""
    found: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in LAUNCHER_ORIGINS:
                    found[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and not node.level:
            # `from harness.core import proc` -> `proc.run(...)`: the attribute is the wrapper's.
            for alias in node.names:
                dotted = f"{node.module}.{alias.name}" if node.module else alias.name
                if dotted in LAUNCHER_ORIGINS:
                    found[alias.asname or alias.name] = dotted
    return found


def _launcher(node: ast.Call, aliases: set[str], modules: dict[str, str]) -> bool:
    """Is this call a process launcher, by what its callee *is* rather than what it is called?"""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id in aliases or func.id in {
            name for name in LAUNCHER_ORIGINS["subprocess"] if name in aliases
        }
    if not isinstance(func, ast.Attribute):
        return False
    origin = modules.get(getattr(func.value, "id", ""))
    if origin is not None and func.attr in LAUNCHER_ORIGINS[origin]:
        return True
    # `harness.core.proc.run(...)` spelled out, with no alias in between: the tail is the origin.
    return bool(
        isinstance(func.value, ast.Attribute)
        and getattr(func.value.value, "id", "") == "proc"
        and func.attr in PROC_LAUNCHERS
    )


def _argv_strings(call: ast.Call) -> Iterator[str]:
    """Every string constant in a launcher's arguments, at any depth (a list, a tuple, a join)."""
    for arg in [*call.args, *(kw.value for kw in call.keywords)]:
        for node in ast.walk(arg):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield node.value


def _argv_names(call: ast.Call) -> Iterator[str]:
    """Every bare name in a launcher's arguments: a module-level path constant is a command too.

    `SCRIPT = REPO / "scripts" / "seam_impact.py"`, then
    `subprocess.run([sys.executable, str(SCRIPT)])`, is the same invocation as spelling the path
    inline one variable later. `harness/tests/test_seam_impact.py` does exactly that, and a scan
    that read only literals put the module in the deletion queue -- the same "path assembled from
    parts" class as a `spec_from_file_location` call.
    """
    for arg in [*call.args, *(kw.value for kw in call.keywords)]:
        for node in ast.walk(arg):
            if isinstance(node, ast.Name):
                yield node.id


def _module_path_constants(tree: ast.AST, names: Name) -> dict[str, set[str]]:
    """Name -> the modules its module-level value spells, from the string parts of that value.

    Only *module-level* assignments: a local rebuilt inside a loop is a value, not a fact about the
    file. An f-string part or a `.format` leaves the parts unresolvable and the entry is empty --
    that is the `declared` class (`importlib`, a path built at runtime), never a guess.
    """
    found: dict[str, set[str]] = {}
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        if value is None:
            continue
        literals = _string_parts(value)
        spelled: set[str] = set()
        for text in literals:
            spelled |= _strings_to_modules(text, names)
        if not spelled:
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found[target.id] = spelled
    return found


def _string_parts(value: ast.expr) -> Iterator[str]:
    """The string constants of a path built from parts, joined the way the expression joins them.

    Two shapes matter here and both are in this tree: `REPO / "scripts" / "x.py"` (a `BinOp` of
    `Path.__truediv__`) and `("uv", "run", "python", "scripts/x.py")` (a tuple of argv words). A
    bare constant is its own one part. Each run of adjacent constants becomes one string, because
    `"scripts"` and `"x.py"` only spell a module when joined.
    """
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        yield value.value
        return
    if isinstance(value, (ast.Tuple, ast.List)):
        run: list[str] = []
        for element in value.elts:
            if isinstance(element, ast.Constant) and isinstance(element.value, str):
                run.append(element.value)
                continue
            if run:
                yield "/".join(run)
                run = []
        if run:
            yield "/".join(run)
        return
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Div):
        parts = [p for p in _path_parts(value.left) + _path_parts(value.right) if p is not None]
        if parts:
            yield "/".join(parts)
        return
    if isinstance(value, ast.Call):
        # `os.path.join(REPO, "scripts", "x.py")`: the arguments, in order, are the parts.
        parts = [p for arg in value.args for p in _path_parts(arg) if p is not None]
        if parts:
            yield "/".join(parts)


def _path_parts(node: ast.expr) -> list[str | None]:
    """One side of a `/` chain, as a string part; `None` for a name that is not a literal."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _path_parts(node.left) + _path_parts(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return [p for arg in node.args for p in _path_parts(arg)]
    return [None]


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
    aliases = _launchers_of(tree)
    modules = _module_aliases(tree)
    constants = _module_path_constants(tree, names)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not _launcher(node, aliases, modules):
            continue
        reached: set[str] = set()
        for text in _argv_strings(node):
            reached |= _strings_to_modules(text, names)
        for name in _argv_names(node):
            reached |= constants.get(name, set())
        for dst in sorted(reached):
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
