"""Find the names in the composition tree that nothing calls.

A rule that exists and is never consulted is indistinguishable, in a green suite, from a rule that
does not exist: `allowed_looks` was defined, exported and called by nobody
(`docs/studies/composition-decisions.md` § 7). This is the check for that class, and
`backend/tests/test_composition_dead_names.py` is the gate over it.

    uv run python scripts/check_dead_names.py            # the triage table; exit 1 on a new name
    uv run python scripts/check_dead_names.py --all      # and the test-only names
    uv run pytest backend/tests/test_composition_dead_names.py -q

**Method: parse, never import.** `ast`, no execution, so the check costs one pass over ~600 files
(~0.7 s) and cannot be poisoned by import order or a slow fixture.

**What counts as a consumer.** A reference outside the symbol's own definition, in `backend/app` or
`scripts`. These do not count, each for a stated reason:

| not a consumer | why |
|---|---|
| the definition itself | a name that reads itself is not a reader; recursion is still dead |
| an import, a re-export, an `__all__` string | a promise to call, not a call (`allowed_looks`) |
| a test | the falsifier, not the caller; "test-only" is printed as its own class |
| `scripts/composition_workbench/` | a dev-only experiment (`check_sizes.py` exempts it too) |

A local import (`from m import x` inside a function) *is* a use: the caller needed it there. The
same line at module level is a re-export, and is not.

**What the sweep cannot see.** A name reached through a string (`getattr`, a dict key) reads as
dead; the composition registers name their consumers as strings, which is why this study needed a
sweep at all. A reference whose root object is a module-level name of the same name in an unrelated
file reads as used (over-approximate on purpose: a missed finding costs one review, a false dead
name costs a red the next refactor has to argue with). A private name (`_helper`) is not swept.

**The register** is the triage of everything the sweep still sees. It is a claim with an owner, not
a waiver: `public` names the caller the name is for, `waiting` names the task that will wire it,
`frozen` names the file whose owning task lands first. A name outside the register fails the gate
the day it lands. A row whose symbol is gone, or which has gained a consumer, is printed as
`REMOVE` — bookkeeping, not a gate, because a red raised by *another* task's landing teaches people
to weaken the check.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
TREE = ROOT / "backend/app/composition"

#: Where a use counts. `production` and `script` are callers; a test is the falsifier.
READER_ROOTS = (
    ("production", ROOT / "backend/app"),
    ("script", ROOT / "scripts"),
    ("test", ROOT / "backend/tests"),
)

#: A dev-only experiment: it is not a consumer (`scripts/check_sizes.py` exempts it too).
DEV_ONLY = ROOT / "scripts/composition_workbench"

#: The triage of every name the sweep can still see. `module.py:NAME` -> "<verdict> — <who>".
#: A row's first word is its verdict, so it cannot be written without choosing one.
REGISTER: dict[str, str] = {
    "intent/pagination.py:WIDOW_FILL_SHARE": (
        "frozen — dead; `geometry.MIN_END_LINES` is the live widow threshold"
        " (`pagination.py:666,669`), and `pagination.py` is TASK-DK0244's file in flight. Delete"
        " the constant when that lands."
    ),
    "intent/pagination.py:heights_from": (
        "frozen — dead; a copy of a mapping nothing reads. `pagination.py` is TASK-DK0244's file in"
        " flight. Delete it when that lands."
    ),
    "intent/pages.py:plan_shapes": (
        "frozen — new code in TASK-DK0244's file: the per-shape pass that calls `plan_sequence`."
        " `pages.py` is that task's file in flight, so the row goes when its caller lands."
    ),
    "intent/pages.py:plan_sequence": (
        "waiting — the pass that gives a page its role (`feature`, `briefs`, `turn`) and without"
        " which every page is `front`/`reading`/`close`: TASK-DK0244 calls it from the slice path"
        " and records the sequence."
    ),
    "intent/furniture.py:table": (
        "waiting — the reserve a role costs a page is a number the plan does not state:"
        " TASK-DK0243 publishes it as the geometry record."
    ),
    "intent/vocabulary.py:consumer_of": (
        "waiting — the register's consumer column is itself unconsumed, which is why this sweep"
        " exists: TASK-DK0247 reports a decision surface that has no consumer."
    ),
    "intent/vocabulary.py:decided": (
        "waiting — a register query (`decided(DROPPED)` is the set to delete) with no reader: the"
        " same class as `consumer_of` beside it. TASK-DK0247 writes the checks these exist for."
        " Reported, no task yet."
    ),
    "intent/report.py:diagnose_overflow": (
        "waiting — `page.over-box` says a page is over its box and nothing says by how much or"
        " where; four tests call it and the path that fails the build does not. `report.py` is"
        " TASK-DK0244's file in flight."
    ),
    "page_measure.py:pointer_headline": (
        "waiting — outside the audit's sweep, which read `intent/` only. The pointer row's height"
        " is measured inline at `look_measure.py:96` and its text is never clipped: fold the two"
        " into one rule or delete both. Reported, no task yet."
    ),
    "stance/typography.py:DEFAULT_MEASURE": (
        "waiting — outside the audit's sweep, which read `intent/` only. The fallback a stance that"
        " omits `[measure]` should get; `stance_file._measure` requires the keys and never falls"
        " back to it. Reported, no task yet."
    ),
    "intent/profile.py:SHAPES": (
        "waiting — outside the audit's sweep, which read `intent/` only, and behind a name"
        " collision: the workbench's `SHAPES` is `experiments/shapes.py`, a different symbol. This"
        " is the set a shape setting should be validated against. Reported, no task yet."
    ),
}

#: The three ways a name may be unconsumed on purpose. The first word of a register row.
VERDICTS = ("public", "waiting", "frozen")

#: A definition whose body is a scope of its own, so a binding there is not the module's.
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
#: The scopes a *reference* is resolved through. A class body is not one: a class attribute is not
#: visible in its methods, so judging it by the class body would call a global read dead.
_READ_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


class Defined(NamedTuple):
    """One module-level name in the composition tree.

    A `NamedTuple`, not a dataclass: the test loads this file by path, and a dataclass reads
    `sys.modules` to resolve its own annotations, where a by-path module is not.
    """

    path: Path
    name: str
    line: int
    end_line: int
    exported: bool
    #: bucket -> (file, line) for every reference outside the definition.
    used_at: Mapping[str, list[tuple[Path, int]]]

    @property
    def module(self) -> str:
        """How the register names it: relative to the tree, so a move is visible in the diff."""
        return str(self.path.relative_to(TREE))

    @property
    def key(self) -> str:
        return f"{self.module}:{self.name}"

    @property
    def kind(self) -> str:
        """Which of the two findings this name is, from the evidence it has."""
        if not self.used_at:
            return "dead — nothing can call it"
        return "test-only — a test is the falsifier, not the caller"


def is_gated(definition: Defined) -> bool:
    """A name nothing calls is a defect; a name only a test calls is a question to answer."""
    return definition.kind.startswith("dead")


def _exports(tree: ast.Module) -> set[str]:
    """The names a module promises in `__all__`. A promise is not a consumer."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets
        ):
            return {
                element.value
                for element in getattr(node.value, "elts", ())
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            }
    return set()


def _is_final(annotation: ast.expr | None) -> bool:
    """Is this annotation `Final` or `Final[...]`? The tree's convention for a constant."""
    if isinstance(annotation, ast.Name):
        return annotation.id == "Final"
    if isinstance(annotation, ast.Subscript):
        return isinstance(annotation.value, ast.Name) and annotation.value.id == "Final"
    return False


def definitions() -> list[Defined]:
    """Every module-level `def`, `class` and `Final` constant in the tree. Parsed, not imported."""
    found: list[Defined] = []
    for path in sorted(TREE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        exported = _exports(tree)
        for node in tree.body:
            name: str | None = None
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = node.name
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name = node.target.id if _is_final(node.annotation) else None
            if name is None or name.startswith("_"):
                continue  # private: a helper may be called by nobody yet
            found.append(
                Defined(
                    path=path,
                    name=name,
                    line=node.lineno,
                    end_line=node.end_lineno or node.lineno,
                    exported=name in exported,
                    used_at={},
                )
            )
    return found


def _bindings(scope: ast.AST) -> set[str]:
    """What this scope binds itself: a use of that name here is not the module's symbol.

    An import is deliberately absent: `from m import x` inside a function is a use of `x`, while
    the same line at module level is a re-export. `_references` counts the first, not the second.
    """
    names: set[str] = set()
    arguments = getattr(scope, "args", None)
    if arguments is not None:
        for argument in (
            *arguments.posonlyargs,
            *arguments.args,
            *arguments.kwonlyargs,
            arguments.vararg,
            arguments.kwarg,
        ):
            if argument is not None:
                names.add(argument.arg)
    if isinstance(scope, _COMPREHENSIONS):
        for generator in scope.generators:
            names |= {
                node.id for node in ast.walk(generator.target) if isinstance(node, ast.Name)
            }
    todo = list(ast.iter_child_nodes(scope))
    declared_global: set[str] = set()
    while todo:
        node = todo.pop()
        if isinstance(node, _SCOPES):
            # A nested function binds its *name* here; its body is a scope of its own.
            names.add(getattr(node, "name", "") or "")
            continue
        if isinstance(node, _COMPREHENSIONS):
            continue  # its target is bound inside it, per the branch above
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif isinstance(node, ast.Global):
            declared_global |= set(node.names)
        todo.extend(ast.iter_child_nodes(node))
    return names - declared_global


def _root(node: ast.AST) -> str | None:
    """The bare name a chain of calls, items and attributes starts from.

    `pagination.heights_from` starts from `pagination`; `claims().balance` from `claims`;
    `self.table` from `self`, which every method binds as a parameter. So a property of an object
    is not a use of a module-level name with the same name.
    """
    while True:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Call):
            node = node.func
        elif isinstance(node, (ast.Attribute, ast.Subscript)):
            node = node.value
        else:
            return None


def _references(
    node: ast.AST, shadowed: frozenset[str], *, module_scope: bool = True
) -> Iterator[tuple[str, int]]:
    """Every name this subtree reads, skipping the ones an enclosing scope binds."""
    if isinstance(node, (*_READ_SCOPES, *_COMPREHENSIONS)):
        inner = shadowed | _bindings(node)
        for child in ast.iter_child_nodes(node):
            yield from _references(child, frozenset(inner), module_scope=False)
        return
    if isinstance(node, (ast.Import, ast.ImportFrom)) and not module_scope:
        for alias in node.names:  # a local import is a use; a module-level one is a re-export
            yield alias.name.lstrip(".").split(".")[0], node.lineno
        return
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in shadowed:
        yield node.id, node.lineno
    elif isinstance(node, ast.Attribute):
        root = _root(node.value)
        if root is None or root not in shadowed:
            yield node.attr, node.lineno  # `pagination.WIDOW_FILL_SHARE` is a reference
    for child in ast.iter_child_nodes(node):
        yield from _references(child, shadowed, module_scope=module_scope)


def _own_bindings(tree: ast.Module) -> set[str]:
    """Names a module binds to a symbol of its own, so a use of one is not the tree's name.

    `from app.models.notebook_prefs import notebook_prefs as table` binds `table` in that module:
    the identifier there is a SQL table, not `furniture.table`. An import *without* an alias is
    absent on purpose — `from .furniture import table` re-exports the tree's own name, so a use
    further down that module is a use of it.
    """
    names = _bindings(tree)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {alias.asname for alias in node.names if alias.asname}
    return names


def _read_tree() -> tuple[dict[str, list[tuple[str, Path, int]]], dict[Path, set[str]]]:
    """name -> [(bucket, file, line)] over every reader, and file -> the names it binds itself."""
    index: dict[str, list[tuple[str, Path, int]]] = {}
    own: dict[Path, set[str]] = {}
    for bucket, root in READER_ROOTS:
        for path in sorted(root.rglob("*.py")):
            if path.is_relative_to(DEV_ONLY):
                continue  # a dev-only experiment is not a consumer
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (OSError, SyntaxError):
                continue  # a file that does not parse is another test's failure, not ours
            own[path] = _own_bindings(tree)
            for name, line in _references(tree, frozenset()):
                index.setdefault(name, []).append((bucket, path, line))
    return index, own


def sweep() -> list[Defined]:
    """Every name in the tree with no consumer in `backend/app` or `scripts`, in tree order.

    Sorted, so the output is a stable table and not a set.
    """
    index, own = _read_tree()
    found: list[Defined] = []
    for definition in definitions():
        used_at: dict[str, list[tuple[Path, int]]] = {}
        for bucket, path, line in index.get(definition.name, ()):
            if path == definition.path:
                if definition.line <= line <= definition.end_line:
                    continue  # the definition reading itself: a recursive function is still dead
            elif definition.name in own[path]:
                continue  # another module's own `table` is another symbol
            used_at.setdefault(bucket, []).append((path, line))
        if "production" in used_at or "script" in used_at:
            continue
        found.append(definition._replace(used_at=used_at))
    return found


def unexplained(report: list[Defined]) -> list[Defined]:
    """The gate: a name nothing can call, with no row saying why that is allowed."""
    return [
        definition
        for definition in report
        if is_gated(definition) and definition.key not in REGISTER
    ]


def main(argv: list[str] | None = None) -> int:
    """Print the triage table. Exit 1 when a dead name has no register row."""
    args = sys.argv[1:] if argv is None else argv
    report = sweep()
    for definition in report:
        if not is_gated(definition) and "--all" not in args:
            continue
        verdict = REGISTER.get(definition.key, "UNREGISTERED — triage it, or delete it")
        exported = "  (in `__all__`)" if definition.exported else ""
        print(f"{definition.module}:{definition.line}  {definition.name}{exported}")
        print(f"  {definition.kind}")
        print(f"  {verdict}")
        if "--all" in args:
            for bucket, sites in sorted(definition.used_at.items()):
                for path, line in sites[:4]:
                    print(f"  {bucket}: {path.relative_to(ROOT)}:{line}")
    seen = {definition.key for definition in report}
    for key in REGISTER:
        if key not in seen:
            print(f"REMOVE  {key}: the symbol is gone or it has a consumer now")
    unregistered = unexplained(report)
    if unregistered:
        print(f"\n{len(unregistered)} name(s) no consumer can reach, and no row saying why:")
        for definition in unregistered:
            print(f"  {definition.module}:{definition.line}  {definition.name}")
    return 1 if unregistered else 0


if __name__ == "__main__":
    raise SystemExit(main())
