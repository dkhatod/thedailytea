"""Symbol-level import edges for the impact closure.

One import statement carries two facts: the importer executes the named module
(so a change to that module or its package init reaches it), and each bound
name is defined locally or re-exported from another module. Treating the
facade's own imports as the importer's dependency made every re-exported helper
select everything the facade imported -- a test importing `cuts_for` from the
book was selected for a change to `page_end`, and every test importing any
package symbol reached the package's whole eager import tree. Here a re-export
resolves to its defining module with the same weighted distance the raw import
graph walked through the facade, while every re-export facade traversed stays a load-only edge.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .selector_imports import _module_of


@dataclass(frozen=True)
class ModuleSymbols:
    """Top-level names one module defines and the imports binding other names."""

    local: frozenset[str]
    bindings: dict[str, tuple[str, str | None]]
    has_code: bool


@dataclass(frozen=True)
class DependencyEdges:
    """One file's symbol edges, facade load edges and implicit package-init edges."""

    symbols: dict[str, int]
    loads: dict[str, int]
    ancestors: frozenset[str]


SelectionIndex = tuple[
    dict[str, list[tuple[str, int]]],
    dict[str, dict[str, int]],
    dict[str, set[str]],
]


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


def _relative_base(rel_file: str, node: ast.ImportFrom) -> str | None:
    module = _module_of(rel_file)
    package = module if rel_file.endswith("__init__.py") else module.rpartition(".")[0]
    parts = [part for part in package.split(".") if part]
    if node.level:
        if len(parts) < node.level - 1:
            return None
        anchor = parts[: len(parts) - (node.level - 1)]
        return ".".join(anchor + ([node.module] if node.module else []))
    return node.module or ""


def symbols_from_text(text: str, rel_file: str) -> ModuleSymbols:
    """Top-level definitions and import bindings of one module, read without importing it."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return ModuleSymbols(frozenset(), {}, False)
    local: set[str] = set()
    bindings: dict[str, tuple[str, str | None]] = {}
    has_code = False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local.add(node.name)
            has_code = True
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    local.add(target.id)
                    if target.id != "__all__":
                        has_code = True
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            local.add(node.target.id)
            has_code = True
        elif isinstance(node, ast.ImportFrom):
            base = _relative_base(rel_file, node)
            if base is None:
                continue
            for alias in node.names:
                if alias.name != "*":
                    bindings[alias.asname or alias.name] = (base, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bindings[alias.asname or alias.name.split(".")[0]] = (alias.name, None)
    return ModuleSymbols(frozenset(local), bindings, has_code)


def resolve_export(
    rel_file: str,
    alias: str,
    symbols_of: Callable[[str], ModuleSymbols],
    resolve_module: Callable[[str, str], tuple[str, ...]],
    depth: int = 0,
    facades: dict[str, int] | None = None,
) -> tuple[tuple[str, int], ...]:
    """(defining module, raw import hops from rel_file) for one bound name.

    Every re-exporting module visited on the way is recorded in `facades` with
    its raw distance from the importing file, so each intermediate facade is a
    load edge at the distance the unweighted import graph walked it.
    """
    if depth > 8:
        return ()
    symbols = symbols_of(rel_file)
    if alias in symbols.local:
        return ((rel_file, 0),)
    binding = symbols.bindings.get(alias)
    if binding is None:
        return ()
    module, name = binding
    if name is None:
        found = tuple((target, 1) for target in resolve_module(module, rel_file))
    else:
        full = f"{module}.{name}" if module else name
        submodule = resolve_module(full, rel_file)
        if submodule:
            found = tuple((target, 1) for target in submodule)
        else:
            targets: list[tuple[str, int]] = []
            for base_file in resolve_module(module, rel_file):
                for target, hops in resolve_export(
                    base_file, name, symbols_of, resolve_module, depth + 1, facades
                ):
                    targets.append((target, 1 + hops))
            found = tuple(targets)
    if facades is not None and found:
        distance = 1 + depth
        prior = facades.get(rel_file)
        if prior is None or distance < prior:
            facades[rel_file] = distance
    return found


def dependency_edges(
    text: str,
    rel_file: str,
    symbols_of: Callable[[str], ModuleSymbols],
    resolve_module: Callable[[str, str], tuple[str, ...]],
    package_ancestors: Callable[[str], list[str]],
) -> DependencyEdges:
    """Symbol edges with raw-graph weights plus load-only facade and ancestor edges."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return DependencyEdges({}, frozenset(), frozenset())
    symbols: dict[str, int] = {}
    loads: dict[str, int] = {}
    ancestors: set[str] = set()

    def add_symbol(target: str, weight: int) -> None:
        if target not in symbols or weight < symbols[target]:
            symbols[target] = weight
        ancestors.update(package_ancestors(target))

    def add_load(target: str, weight: int) -> None:
        if target not in loads or weight < loads[target]:
            loads[target] = weight
        ancestors.update(package_ancestors(target))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for target in resolve_module(alias.name, rel_file):
                    add_symbol(target, 1)
        elif isinstance(node, ast.ImportFrom):
            base = _relative_base(rel_file, node)
            if base is None:
                continue
            for alias in node.names:
                if alias.name == "*":
                    for target in resolve_module(base, rel_file):
                        add_symbol(target, 1)
                    continue
                full = f"{base}.{alias.name}" if base else alias.name
                submodule = resolve_module(full, rel_file)
                if submodule:
                    for target in submodule:
                        add_symbol(target, 1)
                    continue
                base_files = resolve_module(base, rel_file)
                if not base_files:
                    continue
                handled = False
                for base_file in base_files:
                    base_symbols = symbols_of(base_file)
                    if alias.name in base_symbols.local:
                        add_symbol(base_file, 1)
                        handled = True
                        continue
                    facade = base_file.endswith("/__init__.py") or base_symbols.has_code
                    if facade and alias.name in base_symbols.bindings:
                        facades: dict[str, int] = {}
                        exported = resolve_export(
                            base_file,
                            alias.name,
                            symbols_of,
                            resolve_module,
                            facades=facades,
                        )
                        if exported:
                            for target, hops in exported:
                                add_symbol(target, 1 + hops)
                            for visited, weight in facades.items():
                                add_load(visited, weight)
                            handled = True
                if not handled:
                    for base_file in base_files:
                        add_symbol(base_file, 1)
    return DependencyEdges(symbols, loads, frozenset(ancestors))
