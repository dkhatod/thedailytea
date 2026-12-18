"""Guards that a green suite means something, not guards on the product.

A red team made this suite report success while proving nothing, twice, and
every existing guard stayed green for both.

1. `backend/tests/zzsub/conftest.py` redefined `_isolate_from_local_env`.
   pytest takes a fixture from the *nearest* conftest, so the copy replaced the
   autouse guard for that subtree instead of colliding with it: a probe test
   went pass -> fail and not one existing test changed state. The guard whose
   docstring promises to fail on "a copy of one of these fixtures" kept
   scanning test *modules* only, so its failure list was byte-identical with
   and without the copy.
2. One file held six tests that cannot fail — no assertion, a swallowed
   `assert`, an early-return fixture, `is not None`, a `pytest.skip` in a
   fixture, a non-strict xfail — and the run said
   `4 passed, 1 skipped, 1 xfailed`, rc 0. `tests/assertions.py` holds the
   rule and its frozen census; `conftest.py` fails a new body at its own run.
3. `xfail_strict = true` sets the default, and an explicit `strict=False`
   beats it, so the word in `pyproject.toml` does not close that hatch alone.

The AST helpers below repeat `test_test_architecture.py`'s, which is at its
size budget (580 lines, `scripts/size_budgets.json:1233`); pull both copies
into `tests/ast_support.py` the next time either file is opened for another
reason.
"""

from __future__ import annotations

import ast
import re
import textwrap
from functools import cache
from pathlib import Path

import pytest

from tests.assertions import KNOWN_UNASSERTED, unasserted_tests

TESTS = Path(__file__).resolve().parent


def _modules(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.py")
        if "__pycache__" not in path.parts and path.resolve() != Path(__file__).resolve()
    )


@cache
def _parse(path: str) -> ast.Module:
    return ast.parse(Path(path).read_text(encoding="utf-8"))


def _is_fixture(node: ast.AST) -> bool:
    for decorator in getattr(node, "decorator_list", ()):
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name == "fixture":
            return True
    return False


def _fixtures(tree: ast.Module) -> dict[str, int]:
    """Fixture name -> line, for the fixtures pytest collects from the module."""
    return {
        node.name: node.lineno
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_fixture(node)
    }


def _plant(directory: Path, name: str, source: str) -> Path:
    """Write a violating module so the guard below can be seen to fire."""
    path = directory / name
    path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
    return path


def _unnumbered(violations: list[str]) -> list[str]:
    """The messages without their `:<line>` part, so a probe can spell them out."""
    return [re.sub(r":(\d+):", ":", violation) for violation in violations]


# --- 1. no conftest below the owner shadows a shared fixture -----------------

#: The one conftest that publishes the shared fixtures, and the only one allowed to.
CONFTEST = TESTS / "conftest.py"


def conftest_owned_fixtures() -> frozenset[str]:
    """Every fixture name `tests/conftest.py` publishes, read from its own text.

    Its `__all__` plus every fixture the imports bring into its namespace:
    pytest discovers a fixture in a conftest however it got there, so `stack`
    (from `connect_support`) and `migration_database` (from `db_server`) own a
    name just as `database` does. Read, not hardcoded, so a fixture added to
    any of those modules is guarded without touching this file.
    """
    tree = _parse(str(CONFTEST))
    owned: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            getattr(target, "id", "") == "__all__" for target in node.targets
        ):
            owned |= set(ast.literal_eval(node.value))
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("tests."):
            provider = TESTS / f"{(node.module or '').split('.')[-1]}.py"
            if provider.exists():
                owned |= set(_fixtures(_parse(str(provider))))
    return frozenset(owned)


def conftest_shadowed_fixtures(root: Path, owned: frozenset[str]) -> list[str]:
    """A conftest below the owner redefining or re-exporting a shared fixture.

    `tests/fixtures_*.py` own the names too; they are not conftests, so they
    never appear in this walk.
    """
    owner = CONFTEST.resolve()
    found: list[str] = []
    for path in sorted(root.rglob("conftest.py")):
        if "__pycache__" in path.parts or path.resolve() == owner:
            continue
        where = path.relative_to(root) if path.is_relative_to(root) else path
        tree = _parse(str(path))
        for name, line in _fixtures(tree).items():
            if name in owned:
                found.append(
                    f"{where}:{line}: defines a `{name}` fixture; `conftest.py` owns it"
                    " — a nested conftest overrides it for its subtree, so import it"
                    " instead of copying it"
                )
        for node in tree.body:  # `database = fixtures_db.database` shadows the same way
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in owned:
                    found.append(
                        f"{where}:{node.lineno}: re-exports `{target.id}`; `conftest.py`"
                        " owns it — a nested conftest overrides it for its subtree"
                    )
    return found


def test_no_conftest_shadows_a_shared_fixture() -> None:
    owned = conftest_owned_fixtures()
    assert owned, "`conftest.py` publishes no fixture names, so this guard scans for nothing"
    assert conftest_shadowed_fixtures(TESTS, owned) == []


def test_the_conftest_owner_set_includes_a_fixture_brought_by_import() -> None:
    """`stack` is a conftest fixture through an import, not through `__all__`."""
    assert {"stack", "database", "client", "migration_database"} <= conftest_owned_fixtures()


def test_the_conftest_guard_fires_on_a_nested_copy(tmp_path: Path) -> None:
    (tmp_path / "zzsub").mkdir()
    _plant(
        tmp_path / "zzsub",
        "conftest.py",
        """
        import pytest

        @pytest.fixture(autouse=True)
        def _isolate_from_local_env():
            yield
    """,
    )

    owned = frozenset({"_isolate_from_local_env"})

    assert _unnumbered(conftest_shadowed_fixtures(tmp_path, owned)) == [
        "zzsub/conftest.py: defines a `_isolate_from_local_env` fixture; `conftest.py`"
        " owns it — a nested conftest overrides it for its subtree, so import it"
        " instead of copying it"
    ]


# --- 2. a test body can fail, or it is not a test ----------------------------


def test_a_new_test_body_can_fail() -> None:
    found = unasserted_tests(TESTS)
    assert found.keys() == set(KNOWN_UNASSERTED), (
        "a test names no assertion form, or the frozen census is stale: "
        f"added {sorted(found.keys() - set(KNOWN_UNASSERTED))}, "
        f"gone {sorted(set(KNOWN_UNASSERTED) - found.keys())}"
    )


def test_the_no_assertion_guard_fires_on_a_body_that_cannot_fail(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_quiet.py",
        """
        def test_quiet():
            add(1, 2)
    """,
    )

    assert list(unasserted_tests(tmp_path)) == ["test_quiet.py::test_quiet"]


# --- 3. an xfail cannot report a failure as anything but a failure -----------


def non_strict_xfails(root: Path) -> list[str]:
    """A `pytest.mark.xfail(strict=False)` marker, which turns a failure into xfail.

    `xfail_strict = true` sets the default; an explicit `strict=False` beats it,
    so only source can close this hatch — which is why this reads source.
    """
    found: list[str] = []
    for path in _modules(root):
        for node in ast.walk(_parse(str(path))):
            if not isinstance(node, ast.Call) or getattr(node.func, "attr", "") != "xfail":
                continue
            for keyword in node.keywords:
                if keyword.arg != "strict" or not isinstance(keyword.value, ast.Constant):
                    continue
                if keyword.value.value is False:
                    found.append(
                        f"{path.name}:{node.lineno}: `xfail(strict=False)`; a failure"
                        " here reports as `xfailed`, so the test cannot fail"
                    )
    return found


def test_no_xfail_is_non_strict() -> None:
    assert non_strict_xfails(TESTS) == []


def test_the_default_xfail_is_strict(pytestconfig: pytest.Config) -> None:
    assert pytestconfig.getini("xfail_strict") is True, (
        "`xfail_strict = true` is missing from `pyproject.toml`, so a bare"
        " `pytest.mark.xfail` that starts passing stays invisible"
    )


def test_the_xfail_guard_fires_on_a_non_strict_marker(tmp_path: Path) -> None:
    _plant(
        tmp_path,
        "test_broken.py",
        """
        import pytest

        @pytest.mark.xfail(strict=False)
        def test_broken():
            assert 1 == 2
    """,
    )

    assert _unnumbered(non_strict_xfails(tmp_path)) == [
        "test_broken.py: `xfail(strict=False)`; a failure here reports as `xfailed`,"
        " so the test cannot fail"
    ]


# --- 4. the root hook decides the item is ours before it imports anything -----

ROOT_CONFTEST = TESTS.parents[1] / "conftest.py"


def hook_import_position() -> tuple[int, int] | None:
    """(`is_relative_to` index, first `tests.*` import index) in the root hook.

    Under `harness/tests` the name `tests` is *that* package, so an import placed
    before the path check raised `ModuleNotFoundError` and failed every harness
    test — one real red on a clean tree, in `harness/tests/test_observer.py`.
    """
    tree = _parse(str(ROOT_CONFTEST))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.FunctionDef) and node.name == "pytest_runtest_call"):
            continue
        checked = imported = -1
        for index, statement in enumerate(node.body):
            for child in ast.walk(statement):
                is_import = isinstance(child, ast.ImportFrom) and (child.module or "").startswith(
                    "tests"
                )
                is_check = (
                    isinstance(child, ast.Call)
                    and getattr(child.func, "attr", "") == "is_relative_to"
                )
                if is_import and imported < 0:
                    imported = index
                if is_check and checked < 0:
                    checked = index
        return checked, imported
    return None


def test_the_root_hook_returns_before_it_imports_the_backend_tests() -> None:
    found = hook_import_position()
    assert found is not None, "`pytest_runtest_call` is not in the root conftest"
    checked, imported = found
    assert 0 <= checked < imported, (
        "the root hook imports `tests.*` before it checks the item is under"
        " backend/tests, so every harness/tests run dies with ModuleNotFoundError"
    )
