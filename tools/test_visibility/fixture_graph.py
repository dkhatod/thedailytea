"""AST module index for fixtures, hooks, imports and test entries.

Split from `fixture_closure.py` for the size ceiling and for a real boundary: this
module parses source into fixture definitions, hook functions, import namespaces and
test entries; `fixture_closure.py` owns the conftest-owned graph and the changed-symbol
selection policy over it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

from .selector_closure import Layout, layout_of, module_file_candidates
from .selector_imports import _module_of

_SKIP = frozenset(
    {"__pycache__", ".venv", "node_modules", "dist", "build", ".git", ".cache", "harness-local"}
)


@dataclass(frozen=True)
class _Symbol:
    kind: str
    name: str
    path: str
    params: tuple[str, ...] = ()
    autouse: bool = False
    start: int = 0
    end: int = 0


@dataclass
class _Block:
    start: int
    end: int
    kind: str
    symbols: tuple[_Symbol, ...] = ()
    unknown: bool = False
    names: tuple[str, ...] = ()
    bindings: tuple[tuple[str, str, str], ...] = ()


@dataclass
class _Parsed:
    path: str
    tree: ast.Module
    fixtures: dict[str, _Symbol] = field(default_factory=dict)
    hooks: dict[str, _Symbol] = field(default_factory=dict)
    blocks: list[_Block] = field(default_factory=list)
    module_imports: set[str] = field(default_factory=set)
    dynamic: bool = False


@dataclass(frozen=True)
class _TestEntry:
    nodeid: str
    deps: tuple[str, ...]
    class_fixtures: tuple[_Symbol, ...] = ()
    dynamic: bool = False


def _fixture_symbol(node: ast.FunctionDef | ast.AsyncFunctionDef, rel: str) -> _Symbol | None:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name != "fixture":
            continue
        fixture_name = node.name
        autouse = False
        if isinstance(decorator, ast.Call):
            for keyword in decorator.keywords:
                if keyword.arg == "autouse" and isinstance(keyword.value, ast.Constant):
                    autouse = keyword.value.value is True
                if (
                    keyword.arg == "name"
                    and isinstance(keyword.value, ast.Constant)
                    and isinstance(keyword.value.value, str)
                ):
                    fixture_name = keyword.value.value
        params = tuple(
            arg.arg
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            if arg.arg not in {"self", "cls"}
        )
        start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        return _Symbol(
            "fixture",
            fixture_name,
            rel,
            params,
            autouse,
            start,
            node.end_lineno or node.lineno,
        )
    return None


def _hook_symbol(node: ast.FunctionDef | ast.AsyncFunctionDef, rel: str) -> _Symbol | None:
    if not node.name.startswith("pytest_"):
        return None
    return _Symbol("hook", node.name, rel, (), False, node.lineno, node.end_lineno or node.lineno)


def _usefixtures(node: ast.AST, found: list[str]) -> bool:
    dynamic = False
    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue
        func = child.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name != "usefixtures":
            continue
        for arg in child.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                found.append(arg.value)
            else:
                dynamic = True
    return dynamic


def _dynamic_use(tree: ast.AST) -> bool:
    dynamic = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name == "getfixturevalue":
            dynamic = True
        if name == "usefixtures":
            for arg in node.args:
                if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    dynamic = True
        for keyword in node.keywords:
            if (
                keyword.arg == "indirect"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
            ):
                dynamic = True
    return dynamic


def _absolute_module(rel_file: str, node: ast.ImportFrom) -> str:
    if not node.level:
        return node.module or ""
    module = _module_of(rel_file)
    package = module if rel_file.endswith("__init__.py") else module.rpartition(".")[0]
    parts = [part for part in package.split(".") if part]
    if len(parts) < node.level - 1:
        return ""
    anchor = parts[: len(parts) - (node.level - 1)]
    return ".".join(anchor + ([node.module] if node.module else []))


class FixtureGraph:
    """The parsed module index and namespace resolver for one checkout."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.layout: Layout = layout_of(self.root)
        self.conftests: tuple[str, ...] = ()
        self._parsed: dict[str, _Parsed | None] = {}
        self._resolved: dict[str, str | None] = {}
        self._namespaces: dict[str, dict[str, _Symbol]] = {}
        self._problems: list[str] = []
        self._fixture_names: set[str] = set()
        self._dynamic_paths: set[str] = set()

    def _resolve(self, module: str) -> str | None:
        if module in self._resolved:
            return self._resolved[module]
        found: str | None = None
        for candidate in module_file_candidates(module, self.layout.path_roots):
            if (self.root / candidate).is_file():
                found = candidate
                break
        self._resolved[module] = found
        return found

    def _walk_python(self) -> list[str]:
        found: set[str] = set()
        for name in self.layout.scan_roots:
            base = self.root / name
            if base.is_dir():
                for path in base.rglob("*.py"):
                    parts = path.relative_to(self.root).parts
                    if any(part in _SKIP for part in parts):
                        continue
                    found.add(path.relative_to(self.root).as_posix())
        for path in self.root.glob("*.py"):
            found.add(path.relative_to(self.root).as_posix())
        return sorted(found)

    def _import_bindings(
        self, rel: str, tree: ast.Module
    ) -> tuple[list[tuple[str, str, str]], set[str]]:
        bindings: list[tuple[str, str, str]] = []
        modules: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    source = self._resolve(alias.name)
                    if source:
                        modules.add(source)
            elif isinstance(node, ast.ImportFrom):
                base = _absolute_module(rel, node)
                if not base:
                    continue
                source = self._resolve(base)
                if source:
                    modules.add(source)
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    local = alias.asname or alias.name
                    bindings.append((local, base, alias.name))
                    submodule = self._resolve(f"{base}.{alias.name}") if base else None
                    if submodule:
                        modules.add(submodule)
        return bindings, modules

    def _parse(self, rel: str) -> _Parsed | None:
        if rel in self._parsed:
            return self._parsed[rel]
        path = self.root / rel
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, SyntaxError, ValueError) as exc:
            self._problems.append(f"{rel}: unreadable or unparseable ({type(exc).__name__})")
            self._parsed[rel] = None
            return None
        parsed = _Parsed(rel, tree)
        parsed.dynamic = _dynamic_use(tree)
        if parsed.dynamic:
            self._dynamic_paths.add(rel)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fixture = _fixture_symbol(node, rel)
                hook = _hook_symbol(node, rel)
                if fixture:
                    parsed.fixtures[fixture.name] = fixture
                    self._fixture_names.add(fixture.name)
                    parsed.blocks.append(_Block(fixture.start, fixture.end, "fixture", (fixture,)))
                elif hook:
                    parsed.hooks[hook.name] = hook
                    parsed.blocks.append(_Block(hook.start, hook.end, "hook", (hook,)))
                else:
                    parsed.blocks.append(
                        _Block(node.lineno, node.end_lineno or node.lineno, "other")
                    )
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                parsed.blocks.append(_Block(node.lineno, node.end_lineno or node.lineno, "import"))
            elif isinstance(node, ast.Assign):
                parsed.blocks.append(self._assign_block(node, rel, parsed))
            else:
                parsed.blocks.append(_Block(node.lineno, node.end_lineno or node.lineno, "other"))
        bindings, modules = self._import_bindings(rel, tree)
        parsed.module_imports = modules
        for index, block in enumerate(parsed.blocks):
            if block.kind != "import":
                continue
            node = [
                item
                for item in tree.body
                if isinstance(item, (ast.Import, ast.ImportFrom)) and item.lineno == block.start
            ]
            if not node:
                continue
            item = node[0]
            unknown = False
            node_bindings: list[tuple[str, str, str]] = []
            if isinstance(item, ast.ImportFrom):
                bound = {alias.asname or alias.name for alias in item.names}
                if "*" in bound:
                    unknown = True
                base = _absolute_module(rel, item)
                for local, binding_base, original in bindings:
                    if binding_base == base and local in bound:
                        node_bindings.append((local, binding_base, original))
                if not node_bindings:
                    unknown = True
            else:
                unknown = True
            parsed.blocks[index] = _Block(
                block.start,
                block.end,
                "import",
                (),
                unknown,
                (),
                tuple(node_bindings),
            )
        self._parsed[rel] = parsed
        return parsed

    def _assign_block(self, node: ast.Assign, rel: str, parsed: _Parsed) -> _Block:
        targets = [target for target in node.targets if isinstance(target, ast.Name)]
        if (
            len(targets) == 1
            and targets[0].id == "__all__"
            and isinstance(node.value, (ast.List, ast.Tuple))
        ):
            names: list[str] = []
            unknown = False
            for element in node.value.elts:
                if isinstance(element, ast.Constant) and isinstance(element.value, str):
                    names.append(element.value)
                else:
                    unknown = True
            return _Block(
                node.lineno,
                node.end_lineno or node.lineno,
                "all",
                (),
                unknown,
                tuple(names),
            )
        return _Block(node.lineno, node.end_lineno or node.lineno, "other")

    def _namespace(self, rel: str, seen: set[str]) -> dict[str, _Symbol]:
        cached = self._namespaces.get(rel)
        if cached is not None:
            return cached
        parsed = self._parse(rel)
        if parsed is None:
            return {}
        names: dict[str, _Symbol] = {}
        bindings, _modules = self._import_bindings(rel, parsed.tree)
        for local, base, original in bindings:
            source = self._resolve(base) if base else None
            if source is None:
                continue
            if source in seen or source == rel:
                continue
            symbol = self._namespace(source, seen | {rel}).get(original)
            if symbol is not None:
                names[local] = symbol
        names.update(parsed.fixtures)
        names.update(parsed.hooks)
        self._namespaces[rel] = names
        return names

    def _test_entries(self, rel: str, parsed: _Parsed) -> list[_TestEntry]:
        module_ns = self._namespace(rel, set())
        module_usefixtures: list[str] = []
        module_dynamic = parsed.dynamic
        for node in parsed.tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "pytestmark":
                        module_dynamic = (
                            _usefixtures(node.value, module_usefixtures) or module_dynamic
                        )
        module_autouse = tuple(symbol for symbol in parsed.fixtures.values() if symbol.autouse)
        entries: list[_TestEntry] = []
        for node in parsed.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test_"
            ):
                params = [
                    arg.arg
                    for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs
                    if arg.arg not in {"self", "cls"}
                ]
                usefixtures = list(module_usefixtures)
                dynamic = _usefixtures(node, usefixtures) or module_dynamic
                deps = [
                    *params,
                    *usefixtures,
                    *(symbol.name for symbol in module_autouse),
                ]
                entries.append(
                    _TestEntry(
                        f"{rel}::{node.name}",
                        tuple(deps),
                        tuple(module_ns.values()),
                        dynamic,
                    )
                )
            elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                class_usefixtures: list[str] = []
                class_dynamic = False
                class_fixtures: dict[str, _Symbol] = {}
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        fixture = _fixture_symbol(child, rel)
                        if fixture:
                            class_fixtures[fixture.name] = fixture
                    elif isinstance(child, ast.Assign):
                        for target in child.targets:
                            if isinstance(target, ast.Name) and target.id == "pytestmark":
                                class_dynamic = (
                                    _usefixtures(child.value, class_usefixtures) or class_dynamic
                                )
                class_dynamic = _usefixtures(node, class_usefixtures) or class_dynamic
                class_autouse = tuple(f for f in class_fixtures.values() if f.autouse)
                for child in node.body:
                    if not (
                        isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and child.name.startswith("test_")
                    ):
                        continue
                    params = [
                        arg.arg
                        for arg in child.args.posonlyargs + child.args.args + child.args.kwonlyargs
                        if arg.arg not in {"self", "cls"}
                    ]
                    usefixtures = [*module_usefixtures, *class_usefixtures]
                    dynamic = _usefixtures(child, usefixtures) or class_dynamic or module_dynamic
                    deps = [
                        *params,
                        *usefixtures,
                        *(symbol.name for symbol in module_autouse),
                        *(symbol.name for symbol in class_autouse),
                    ]
                    entries.append(
                        _TestEntry(
                            f"{rel}::{node.name}::{child.name}",
                            tuple(deps),
                            tuple(module_ns.values()) + tuple(class_fixtures.values()),
                            dynamic,
                        )
                    )
        return entries

    def _conftest_chain(self, test_rel: str) -> list[str]:
        test_parent = Path(test_rel).parent
        matches = []
        for conftest in self.conftests:
            parent = Path(conftest).parent
            if parent == test_parent or parent in test_parent.parents or parent == Path("."):
                matches.append(conftest)
        return sorted(
            (path for path in matches if path),
            key=lambda item: len(Path(item).parts),
            reverse=True,
        )

    def _ancestor_conftests(self, conftest: str) -> list[str]:
        parent = Path(conftest).parent
        matches = []
        for other in self.conftests:
            if other == conftest:
                continue
            other_parent = Path(other).parent
            if other_parent == parent:
                continue
            if other_parent == Path(".") or other_parent in parent.parents:
                matches.append(other)
        return sorted(matches, key=lambda item: len(Path(item).parts))
