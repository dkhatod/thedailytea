"""AST closure from conftest-owned fixtures and hooks to the tests that reach them.

A changed `conftest.py` currently selects every test under its directory because pytest
loads it implicitly. This module derives the narrower, static answer from the source tree:
which fixtures and hooks the conftest namespace publishes, which test functions reach each
fixture through parameters, local fixtures, sibling imports and `usefixtures` markers, and
which tests a changed fixture or hook symbol actually reaches. Unknown hooks, autouse
fixtures, dynamic fixture requests, parse failures and lines outside a known fixture, hook,
import or export block fail closed to the directory fanout instead of guessing.

The module is pure AST and file reading: no pytest run, no git call, no global mutable cache. The
shadow selector consumes it behind an explicit preview flag; `scripts/impact.py` selection
is not changed here.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from .fixture_graph import FixtureGraph, _Block, _Symbol
from .selector_common import _is_test_file

_DB_FIXTURE = "database"
_DB_HOOKS = frozenset(
    {"pytest_collection_modifyitems", "pytest_runtest_setup", "pytest_runtest_makereport"}
)
_WORKER_HOOKS = frozenset({"pytest_configure", "pytest_unconfigure"})
_HOOK_POLICIES = {
    **dict.fromkeys(_DB_HOOKS, "database"),
    **dict.fromkeys(_WORKER_HOOKS, "conftest_fixtures"),
}


@dataclass(frozen=True)
class FixtureDecision:
    path: str
    symbols: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()
    fail_closed: bool = False
    reason: str = ""
    fanout: tuple[str, ...] = ()

    @property
    def selected(self) -> tuple[str, ...]:
        return self.fanout if self.fail_closed else self.tests


@dataclass(frozen=True)
class FixturePreview:
    tests: tuple[str, ...]
    fail_closed: tuple[str, ...]
    decisions: tuple[FixtureDecision, ...]


class FixtureClosure(FixtureGraph):
    """The fixture/hook graph and the changed-symbol decisions over one checkout."""

    def __init__(self, root: str | Path) -> None:
        super().__init__(root)
        self.conftests: tuple[str, ...] = ()
        self.fixture_modules: tuple[str, ...] = ()
        self.fixture_sources: dict[str, tuple[str, ...]] = {}
        self.autouse: frozenset[str] = frozenset()
        self.nodeid_closures: dict[str, tuple[str, ...]] = {}
        self.tests_by_fixture: dict[str, tuple[str, ...]] = {}
        self.shadows: tuple[str, ...] = ()
        self.problems: tuple[str, ...] = ()
        self.dynamic: tuple[str, ...] = ()
        self._test_files: tuple[str, ...] = ()
        self._owned: set[str] = set()
        self._shadowed: dict[str, str] = {}
        self._conftest_fixtures: dict[str, dict[str, _Symbol]] = {}
        self._conftest_fixture_tests: tuple[str, ...] = ()
        self._build()

    def _discover_providers(self) -> None:
        conftests = sorted(path for path in self._walk_python() if Path(path).name == "conftest.py")
        self.conftests = tuple(conftests)
        self._owned.update(conftests)
        providers: set[str] = set()
        queue: list[tuple[str, str]] = []
        for conftest in conftests:
            parsed = self._parse(conftest)
            if parsed is None:
                continue
            prefix = Path(conftest).parent.as_posix()
            for module in parsed.module_imports:
                if _is_test_file(module) or Path(module).name == "conftest.py":
                    continue
                in_scope = (
                    module.startswith(prefix.rstrip(".") + "/") if prefix not in ("", ".") else True
                )
                if in_scope and module != conftest:
                    queue.append((module, prefix))
        while queue:
            module, prefix = queue.pop(0)
            if module in providers:
                continue
            providers.add(module)
            parsed = self._parse(module)
            if parsed is None:
                continue
            for imported in sorted(parsed.module_imports):
                if imported in providers or _is_test_file(imported):
                    continue
                if Path(imported).name == "conftest.py":
                    continue
                in_scope = (
                    imported.startswith(prefix.rstrip(".") + "/")
                    if prefix not in ("", ".")
                    else True
                )
                if in_scope and imported != module:
                    queue.append((imported, prefix))
        self.fixture_modules = tuple(sorted(providers))
        self._owned.update(providers)

    def _build(self) -> None:
        self._discover_providers()
        self._test_files = tuple(path for path in self._walk_python() if _is_test_file(path))
        self._conftest_fixtures = {
            conftest: {
                name: symbol
                for name, symbol in self._namespace(conftest, set()).items()
                if symbol.kind == "fixture"
            }
            for conftest in self.conftests
        }
        fixture_sources: dict[str, set[str]] = {}
        for name in self._fixture_names:
            fixture_sources.setdefault(name, set())
        for conftest in self.conftests:
            for name, symbol in self._conftest_fixtures[conftest].items():
                fixture_sources.setdefault(name, set()).add(symbol.path)
        for parsed in [self._parse(path) for path in self._owned]:
            if parsed is None:
                continue
            for name, symbol in parsed.fixtures.items():
                fixture_sources.setdefault(name, set()).add(symbol.path)
        tests_by_fixture: dict[str, set[str]] = {name: set() for name in fixture_sources}
        nodeid_closures: dict[str, tuple[str, ...]] = {}
        shadows: list[str] = []
        for conftest in self.conftests:
            inherited: dict[str, _Symbol] = {}
            for ancestor in self._ancestor_conftests(conftest):
                inherited.update(self._conftest_fixtures[ancestor])
            for name, symbol in self._conftest_fixtures[conftest].items():
                if name in inherited and inherited[name].path != symbol.path:
                    message = f"{conftest}: fixture {name} shadows {inherited[name].path}"
                    shadows.append(message)
                    self._shadowed.setdefault(conftest, message)
        dynamic_paths: set[str] = set()
        for test_rel in self._test_files:
            parsed = self._parse(test_rel)
            if parsed is None:
                continue
            chain = self._conftest_chain(test_rel)
            conftest_ns: dict[str, _Symbol] = {}
            ancestors: dict[str, _Symbol] = {}
            for conftest in reversed(chain):
                namespace = self._namespace(conftest, set())
                for name, symbol in namespace.items():
                    if symbol.kind != "fixture":
                        continue
                    if name in ancestors and ancestors[name].path != symbol.path:
                        message = f"{conftest}: fixture {name} shadows {ancestors[name].path}"
                        shadows.append(message)
                        self._shadowed.setdefault(conftest, message)
                    ancestors[name] = symbol
                    conftest_ns[name] = symbol
            module_ns = {
                name: symbol
                for name, symbol in self._namespace(test_rel, set()).items()
                if symbol.kind == "fixture"
            }
            entries = self._test_entries(test_rel, parsed)
            if any(entry.dynamic for entry in entries):
                dynamic_paths.add(test_rel)
            for entry in entries:
                if entry.dynamic:
                    continue
                context = dict(conftest_ns)
                context.update(module_ns)
                context.update({symbol.name: symbol for symbol in entry.class_fixtures})
                seen: set[str] = set()
                pending = list(entry.deps)
                while pending:
                    name = pending.pop()
                    if name in seen:
                        continue
                    seen.add(name)
                    symbol = context.get(name)
                    if symbol is not None and symbol.kind == "fixture":
                        pending.extend(symbol.params)
                        fixture_sources.setdefault(name, set()).add(symbol.path)
                nodeid_closures[entry.nodeid] = tuple(sorted(seen))
                for name in seen:
                    tests_by_fixture.setdefault(name, set()).add(entry.nodeid)
            for name, symbol in parsed.fixtures.items():
                fixture_sources.setdefault(name, set()).add(symbol.path)
        for conftest in self.conftests:
            for name, symbol in self._conftest_fixtures[conftest].items():
                fixture_sources.setdefault(name, set()).add(symbol.path)
        for name in self._fixture_names:
            fixture_sources.setdefault(name, set())
        self.fixture_sources = {
            name: tuple(sorted(paths)) for name, paths in sorted(fixture_sources.items())
        }
        autouse_names = {
            name
            for conftest_fixtures in self._conftest_fixtures.values()
            for name, symbol in conftest_fixtures.items()
            if symbol.autouse
        }
        for path in self._owned:
            parsed_owned = self._parse(path)
            if parsed_owned is not None:
                autouse_names.update(
                    symbol.name for symbol in parsed_owned.fixtures.values() if symbol.autouse
                )
        self.autouse = frozenset(autouse_names)
        self.nodeid_closures = dict(sorted(nodeid_closures.items()))
        self.tests_by_fixture = {
            name: tuple(sorted(nodeids))
            for name, nodeids in sorted(
                {name: set(nodeids) for name, nodeids in tests_by_fixture.items()}.items()
            )
        }
        for name in self._fixture_names:
            self.tests_by_fixture.setdefault(name, ())
        self.shadows = tuple(sorted(set(shadows)))
        self.problems = tuple(sorted(set(self._problems)))
        self.dynamic = tuple(sorted(dynamic_paths | self._dynamic_paths))
        conftest_names = {
            name
            for fixtures in self._conftest_fixtures.values()
            for name, symbol in fixtures.items()
            if not symbol.autouse
        }
        conftest_tests: set[str] = set()
        for name in conftest_names:
            conftest_tests.update(self.tests_by_fixture.get(name, ()))
        self._conftest_fixture_tests = tuple(sorted(conftest_tests))

    def owned(self, path: str) -> bool:
        return path in self._owned

    def fanout(self, path: str) -> tuple[str, ...]:
        directory = Path(path).parent.as_posix()
        prefix = "" if directory in ("", ".") else f"{directory}/"
        return tuple(test for test in self._test_files if test.startswith(prefix))

    def tests_reaching(self, fixture: str) -> tuple[str, ...]:
        return self.tests_by_fixture.get(fixture, ())

    def files_reaching(self, fixture: str) -> tuple[str, ...]:
        return tuple(sorted({nodeid.split("::")[0] for nodeid in self.tests_reaching(fixture)}))

    def _dynamic_in_scope(self, path: str) -> str | None:
        parent = Path(path).parent
        for dynamic in self.dynamic:
            dynamic_path = Path(dynamic)
            if dynamic_path == parent or parent in dynamic_path.parents:
                return dynamic
            if dynamic_path.parent == parent:
                return dynamic
        return None

    def _fail(self, path: str, reason: str, symbols: set[str]) -> FixtureDecision:
        return FixtureDecision(
            path,
            tuple(sorted(symbols)),
            (),
            True,
            reason,
            self.fanout(path),
        )

    def decide_path(self, path: str, lines: Iterable[int] | None = None) -> FixtureDecision | None:
        if path not in self._owned:
            return None
        symbols_selected: set[str] = set()
        selected_nodeids: set[str] = set()
        if path in self._shadowed:
            return self._fail(path, f"shadow: {self._shadowed[path]}", symbols_selected)
        dynamic = self._dynamic_in_scope(path)
        if dynamic is not None:
            return self._fail(path, f"dynamic fixture request in {dynamic}", symbols_selected)
        parsed = self._parse(path)
        if parsed is None:
            return self._fail(path, "parse failure", symbols_selected)
        if lines is None:
            return self._fail(path, "file-level change cannot attribute a symbol", symbols_selected)
        changed = set(lines)
        if not changed:
            return self._fail(path, "no changed lines to attribute", symbols_selected)
        matched = [
            block
            for block in parsed.blocks
            if block.start <= max(changed) and block.end >= min(changed)
        ]
        matched = [
            block for block in matched if any(block.start <= line <= block.end for line in changed)
        ]
        if not matched:
            return self._fail(
                path, "unattributed line outside fixture or hook blocks", symbols_selected
            )

        def apply_symbol(symbol: _Symbol) -> FixtureDecision | None:
            if symbol.kind == "fixture":
                if symbol.autouse:
                    return self._fail(path, f"autouse fixture {symbol.name}", symbols_selected)
                symbols_selected.add(symbol.name)
                selected_nodeids.update(self.tests_by_fixture.get(symbol.name, ()))
                return None
            policy = _HOOK_POLICIES.get(symbol.name)
            if policy is None:
                return self._fail(path, f"unknown hook {symbol.name}", symbols_selected)
            symbols_selected.add(symbol.name)
            if policy == "database":
                selected_nodeids.update(self.tests_by_fixture.get(_DB_FIXTURE, ()))
            else:
                selected_nodeids.update(self._conftest_fixture_tests)
            return None

        for block in matched:
            if block.kind == "other":
                return self._fail(
                    path, "unattributed code outside fixture or hook blocks", symbols_selected
                )
            if block.kind == "import":
                resolved_imports: list[_Symbol] = []
                if block.unknown or not block.bindings:
                    return self._fail(
                        path,
                        "import names a non-fixture symbol or an unknown name",
                        symbols_selected,
                    )
                for _local, base, original in block.bindings:
                    source = self._resolve(base) if base else None
                    symbol = self._namespace(source, {path}).get(original) if source else None
                    if symbol is None or symbol.kind not in {"fixture", "hook"}:
                        return self._fail(
                            path,
                            "import names a non-fixture symbol or an unknown name",
                            symbols_selected,
                        )
                    resolved_imports.append(symbol)
                block = _Block(block.start, block.end, "import", tuple(resolved_imports))
            if block.kind == "all":
                namespace = self._namespace(path, set())
                resolved: list[_Symbol] = []
                for name in block.names:
                    symbol = namespace.get(name)
                    if symbol is None:
                        return self._fail(
                            path,
                            "export names an unknown symbol",
                            symbols_selected,
                        )
                    resolved.append(symbol)
                if block.unknown or not resolved:
                    return self._fail(
                        path,
                        "export names a non-fixture symbol or an unknown name",
                        symbols_selected,
                    )
                block = _Block(block.start, block.end, "all", tuple(resolved))
            for symbol in block.symbols:
                failed = apply_symbol(symbol)
                if failed is not None:
                    return failed
        tests = tuple(sorted({nodeid.split("::")[0] for nodeid in selected_nodeids}))
        return FixtureDecision(path, tuple(sorted(symbols_selected)), tests)

    def decide(self, changes: Mapping[str, Iterable[int] | None]) -> tuple[FixtureDecision, ...]:
        decisions = []
        for path in sorted(changes):
            decision = self.decide_path(path, changes[path])
            if decision is not None:
                decisions.append(decision)
        return tuple(decisions)

    def preview(self, changes: Mapping[str, Iterable[int] | None]) -> FixturePreview:
        decisions = self.decide(changes)
        selected: set[str] = set()
        failed: list[str] = []
        for decision in decisions:
            selected.update(decision.selected)
            if decision.fail_closed:
                failed.append(f"{decision.path}: {decision.reason}")
        return FixturePreview(tuple(sorted(selected)), tuple(failed), decisions)


def build(root: str | Path) -> FixtureClosure:
    """Build the fixture/hook closure for the checkout at `root`."""
    return FixtureClosure(root)
