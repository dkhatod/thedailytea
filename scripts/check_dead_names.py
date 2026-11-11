"""Find the names in the composition tree that nothing calls.

A rule that exists and is never consulted is indistinguishable, in a green suite, from a rule that
does not exist: `allowed_looks` was defined, exported and called by nobody
(`docs/studies/composition-decisions.md` § 7). This is the check for that class, and
`backend/tests/test_composition_dead_names.py` is the gate over it.

    uv run python scripts/check_dead_names.py            # the triage table; exit 1 on a new name
    uv run python scripts/check_dead_names.py --all      # and the test-only names
    uv run pytest backend/tests/test_composition_dead_names.py -q

**Method: parse, never import.** `ast`, no execution, so the check costs one pass over ~600 files
(~1.2 s) and cannot be poisoned by import order or a slow fixture.

**The guarantee, stated exactly.** The sweep reports **a name with no resolved reference**. It does
not prove "nothing can call this", and it does not prove a name is unreachable. Four findings, and
only the first is a failure:

| finding | meaning |
|---|---|
| `dead` | no resolved reference |
| `uncertain` | reached only through a string, which the AST cannot follow |
| `test-only` | a test refers to it — a policy choice, printed so the choice is visible |
| a register row | `public` / `waiting` / `frozen`: who it is for, or which task holds the file |

**What counts as a reference.** A read of the name outside its own definition, in `backend/app` or
`scripts`. These are not references, each for a stated reason:

| not a reference | why |
|---|---|
| the definition itself | a name that reads itself is not a reader; recursion is still dead |
| an import, a re-export, an `__all__` string | a promise to call, not a call (`allowed_looks`) |
| a test | the falsifier, not the caller; "test-only" is printed as its own class |
| `scripts/composition_workbench/` | a dev-only experiment (`check_sizes.py` exempts it too) |

**An import is not a reference; a read of the binding is.** `from m import x` counts only when `x`
is read afterwards, at module level or inside a function. `from m import x as y` binds `y` back to
`x`, so a read of `y` — here or in a module that imports `y` — is a read of `x`.

**Where resolution cannot answer, it says `uncertain`.** A name that appears as a string in a
lookup position (`getattr`/`setattr`/`hasattr`/`delattr`, a dict or subscript key, a `match` value)
may be reached at run time, and the sweep cannot follow it. It is printed, not gated. Prose is not a
lookup: a name mentioned in a docstring is still `dead`.

**What the sweep cannot prove**, and does not claim:

- **Whole-program reachability.** Two uncalled functions that call each other are each other's
  references, so a mutual-recursion group escapes. This finds unreferenced names, not unreachable
  code.
- **A name reached through a string.** `uncertain` says so; it does not prove absence.
- **That a `test-only` name works.** "A test refers to it" is not "the feature is used".

A reference whose root object is a module-level name of the same name in an unrelated file reads as
used (over-approximate on purpose: a missed finding costs one review, a false `dead` invites a live
function's deletion). A private name (`_helper`) is not swept.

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
from collections.abc import Iterator, Mapping, Sequence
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
    "intent/report.py:diagnose_overflow": (
        "waiting — `page.over-box` says a page is over its box and nothing says by how much or"
        " where; four tests call it and the path that fails the build does not. `report.py` is"
        " TASK-DK0244's file in flight."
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
    #: The tree this definition belongs to, so `module` reads the same for a throwaway one.
    tree: Path
    #: A string in a lookup position spells this name: the AST cannot follow that.
    dynamic: bool = False

    @property
    def module(self) -> str:
        """How the register names it: relative to the tree, so a move is visible in the diff."""
        return str(self.path.relative_to(self.tree))

    @property
    def key(self) -> str:
        return f"{self.module}:{self.name}"

    @property
    def kind(self) -> str:
        """Which finding this name is, from the evidence it has."""
        if self.used_at:
            return "test-only — a test refers to it, not a production caller"
        if self.dynamic:
            return "uncertain — a string spells this name in a lookup position"
        return "dead — no resolved reference"


def is_gated(definition: Defined) -> bool:
    """Only "no reference at all" fails. A question the sweep cannot answer is printed."""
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


def definitions(tree: Path = TREE) -> list[Defined]:
    """Every module-level `def`, `class` and `Final` constant in the tree. Parsed, not imported."""
    found: list[Defined] = []
    for path in sorted(tree.rglob("*.py")):
        module = ast.parse(path.read_text(encoding="utf-8"))
        exported = _exports(module)
        for node in module.body:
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
                    tree=tree,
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
    node: ast.AST,
    shadowed: frozenset[str],
    aliases: Mapping[str, str],
    *,
    module_scope: bool = True,
) -> Iterator[tuple[str, int]]:
    """Every name this subtree reads, skipping the ones an enclosing scope binds.

    An import statement yields nothing: the binding it creates is not a read. What *is* a read is a
    later use of the name, and that use is resolved through `aliases` — `from m import x as y`, then
    `y`, is a read of `x`.
    """
    if isinstance(node, (*_READ_SCOPES, *_COMPREHENSIONS)):
        inner = shadowed | _bindings(node)
        for child in ast.iter_child_nodes(node):
            yield from _references(child, frozenset(inner), aliases, module_scope=False)
        return
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in shadowed:
        yield aliases.get(node.id, node.id), node.lineno
    elif isinstance(node, ast.Attribute):
        root = _root(node.value)
        if root is None or root not in shadowed:
            yield node.attr, node.lineno  # `pagination.WIDOW_FILL_SHARE` is a reference
    for child in ast.iter_child_nodes(node):
        yield from _references(child, shadowed, aliases, module_scope=module_scope)


def _module_name(path: Path, root: Path) -> str:
    """The dotted name a file is imported by, from the root it was found under."""
    parts = path.relative_to(root).with_suffix("").parts
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _module_of(text: str, importer: str) -> str | None:
    """Resolve the module text of an `import` to the dotted name of a module we have parsed.

    An absolute path is itself; a relative one counts its dots up from the importing module.
    """
    if not text.startswith("."):
        return text
    depth = len(text) - len(text.lstrip("."))
    rest = text[depth:]
    parts = importer.split(".")[: -depth] if depth <= len(importer.split(".")) else []
    if not parts:
        return None
    return ".".join([*parts, *([rest] if rest else [])])


def _alias_tables(
    parsed: Sequence[tuple[str, Path, ast.Module]], names: Mapping[Path, str]
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """`module -> {local name -> imported name}` and `module -> {local name -> module}`.

    `from m import x as y` is both, because `x` may itself be an alias inside `m`. `from m import y`
    is the second: a read of `y` may be a read of whatever `m` calls `y`.

    Only `from ... import` is recorded. `import x.y as z` is read through `z.y` — an attribute — and
    the attribute case already counts that, so recording `z -> y` would invent a name.
    """
    renames: dict[str, dict[str, str]] = {}
    origins: dict[str, dict[str, str]] = {}
    for _, path, module in parsed:
        here = names[path]
        for node in ast.walk(module):
            if not isinstance(node, ast.ImportFrom):
                continue
            source = _module_of("." * node.level + (node.module or ""), here)
            if source is None:
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                origins.setdefault(here, {})[alias.asname or alias.name] = source
                if alias.asname:
                    renames.setdefault(here, {})[alias.asname] = alias.name
    return renames, origins


def _resolve(
    name: str,
    here: str,
    renames: Mapping[str, Mapping[str, str]],
    origins: Mapping[str, Mapping[str, str]],
) -> str:
    """The name a read of `name` in module `here` stands for, following aliases across modules.

    `from m import target as shortcut`, then `shortcut()`: the read is of `target`. `from naming
    import shortcut`, then `shortcut()`: `naming` may alias `shortcut` to something else, and the
    chain continues there. A name that no module renames is itself.
    """
    module, current = here, name
    seen: set[tuple[str, str]] = set()
    while (module, current) not in seen:
        seen.add((module, current))
        renamed = renames.get(module, {}).get(current)
        source = origins.get(module, {}).get(current)
        if renamed is not None and source is not None:
            module, current = source, renamed
        elif source is not None:
            module, current = source, current
        elif renamed is not None:
            current = renamed
        else:
            return current
    return current


#: Calls whose string argument names an attribute: the AST cannot follow the name.
_LOOKUP_CALLS = frozenset({"getattr", "setattr", "hasattr", "delattr"})


def _dynamic(tree: ast.Module) -> set[str]:
    """Strings that could name a symbol at run time: a lookup this sweep cannot follow.

    `getattr(rules, "name")`, `registry["name"]`, `{"name": value}` and `case "name"` are all
    positions where a string selects a name. A docstring is not one: prose mentions names without
    reaching them, and counting it would make every name a comment mentions uncertain.
    """
    found: set[str] = set()

    def take(node: ast.expr | None) -> None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            callee = node.func
            called = callee.id if isinstance(callee, ast.Name) else getattr(callee, "attr", "")
            if called in _LOOKUP_CALLS:
                for argument in node.args[1:]:
                    take(argument)
        elif isinstance(node, ast.Dict):
            for key in node.keys:
                take(key)
        elif isinstance(node, ast.Subscript):
            take(node.slice)
        elif isinstance(node, ast.MatchValue):
            take(node.value)
    return found


def _own_bindings(tree: ast.Module) -> set[str]:
    """Names a module binds to a symbol of its own, so a read of one is not the tree's name.

    `from app.models.notebook_prefs import notebook_prefs as table` binds `table` in that module:
    the identifier there is a SQL table, not `furniture.table`. An import *without* an alias is
    absent on purpose — `from .furniture import table` re-exports the tree's own name, so a read
    further down that module is a read of it.
    """
    names = _bindings(tree)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {alias.asname for alias in node.names if alias.asname}
    return names


class Reading(NamedTuple):
    """What one pass over the readers found."""

    #: name -> [(bucket, file, line)], every read in the tree.
    index: Mapping[str, list[tuple[str, Path, int]]]
    #: file -> the names it binds to a symbol of its own.
    own: Mapping[Path, set[str]]
    #: strings in a lookup position, which could name a symbol at run time.
    dynamic: frozenset[str]


def _read_tree(roots: Sequence[tuple[str, Path]] = READER_ROOTS) -> Reading:
    """Every reader, parsed once; reads resolve against their own module and the aliases it imports.

    Two passes, and not as an optimisation: an alias is a property of the module that declares it,
    so all declarations must be known before any read is resolved. A single tree-wide alias map is
    not equivalent — one module's `import A4 as box` would rename every read of `box` everywhere,
    and a live function would be reported dead.
    """
    parsed: list[tuple[str, Path, ast.Module]] = []
    names: dict[Path, str] = {}
    for bucket, root in roots:
        for path in sorted(root.rglob("*.py")):
            if path.is_relative_to(DEV_ONLY):
                continue  # a dev-only experiment is not a consumer
            try:
                module = ast.parse(path.read_text(encoding="utf-8"))
            except (OSError, SyntaxError):
                continue  # a file that does not parse is another test's failure, not ours
            parsed.append((bucket, path, module))
            names[path] = _module_name(path, root)
    renames, origins = _alias_tables(parsed, names)
    index: dict[str, list[tuple[str, Path, int]]] = {}
    own: dict[Path, set[str]] = {}
    dynamic: set[str] = set()
    for bucket, path, module in parsed:
        here = names[path]
        resolved = {
            local: _resolve(local, here, renames, origins)
            for local in (*renames.get(here, {}), *origins.get(here, {}))
        }
        own[path] = _own_bindings(module)
        spelled = _dynamic(module)
        # A dynamic string may spell either a name or the alias this module imports it under.
        dynamic |= spelled | {resolved.get(one, one) for one in spelled}
        for name, line in _references(module, frozenset(), resolved):
            index.setdefault(name, []).append((bucket, path, line))
    return Reading(index=index, own=own, dynamic=frozenset(dynamic))


def sweep(tree: Path = TREE, roots: Sequence[tuple[str, Path]] = READER_ROOTS) -> list[Defined]:
    """Every name in `tree` with no production reader, in tree order.

    `tree` and `roots` are the two things a test has to change; the script uses the real ones.
    Sorted, so the output is a stable table and not a set.
    """
    reading = _read_tree(roots)
    found: list[Defined] = []
    for definition in definitions(tree):
        used_at: dict[str, list[tuple[Path, int]]] = {}
        for bucket, path, line in reading.index.get(definition.name, ()):
            if path == definition.path:
                if definition.line <= line <= definition.end_line:
                    continue  # the definition reading itself: a recursive function is still dead
            elif definition.name in reading.own[path]:
                continue  # another module's own `table` is another symbol
            used_at.setdefault(bucket, []).append((path, line))
        if "production" in used_at or "script" in used_at:
            continue
        found.append(
            definition._replace(used_at=used_at, dynamic=definition.name in reading.dynamic)
        )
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
        if "test-only" in definition.kind and "--all" not in args:
            continue  # printed only when asked: a test refers to it, and that is a policy choice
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
