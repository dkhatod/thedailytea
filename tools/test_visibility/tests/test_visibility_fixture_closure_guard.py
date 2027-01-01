"""Real-tree guards and shadow preview tests for the fixture/hook closure helper."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from selector_fixture import _repo  # noqa: E402

from tools.test_visibility import (  # noqa: E402
    fixture_closure,
    selector,
    selector_closure,
    selector_command,
    selector_data,
)


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _fixture_defs(tree: ast.Module) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
            if name == "fixture":
                args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
                out[node.name] = [arg.arg for arg in args if arg.arg not in {"self", "cls"}]
    return out


def _test_funcs(tree: ast.Module) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test_"
        ):
            args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            out.append((node.name, [arg.arg for arg in args]))
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith(
                    "test_"
                ):
                    args = sub.args.posonlyargs + sub.args.args + sub.args.kwonlyargs
                    out.append((f"{node.name}::{sub.name}", [arg.arg for arg in args]))
    return out


def _independent_database_nodeids(root: Path) -> set[str]:
    tests_dir = root / "backend" / "tests"
    modules = {path.stem: path for path in sorted(tests_dir.rglob("*.py"))}
    trees = {path: _parse(path) for path in sorted(tests_dir.rglob("*.py"))}
    defs: dict[Path, dict[str, list[str]]] = {
        path: _fixture_defs(tree) for path, tree in trees.items()
    }
    conftest = tests_dir / "conftest.py"
    conf_defs = dict(defs.get(conftest, {}))
    for node in trees[conftest].body:
        if isinstance(node, ast.ImportFrom) and node.module:
            path = modules.get(node.module.split(".")[-1])
            if path is None:
                continue
            for alias in node.names:
                if alias.name in defs.get(path, {}):
                    conf_defs[alias.name] = defs[path][alias.name]
    found: set[str] = set()
    for path in sorted(trees):
        if not path.name.startswith("test_"):
            continue
        tree = trees[path]
        local_defs = dict(defs.get(path, {}))
        extra_defs: dict[str, list[str]] = {}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module:
                source = modules.get(node.module.split(".")[-1])
                if source is None:
                    continue
                for alias in node.names:
                    if alias.name in defs.get(source, {}):
                        extra_defs[alias.name] = defs[source][alias.name]
        rel = path.relative_to(root).as_posix()
        for name, params in _test_funcs(tree):
            seen: set[str] = set()
            pending = list(params)
            while pending:
                current = pending.pop()
                if current in seen:
                    continue
                seen.add(current)
                for table in (local_defs, extra_defs, conf_defs):
                    if current in table:
                        pending.extend(table[current])
                        break
            if "database" in seen:
                found.add(f"{rel}::{name}")
    return found


def _conftest_owned_fixtures(root: Path) -> set[str]:
    tests_dir = root / "backend" / "tests"
    conftest = tests_dir / "conftest.py"
    owned = set(_fixture_defs(_parse(conftest)))
    for node in _parse(conftest).body:
        if not isinstance(node, ast.ImportFrom) or not node.module:
            continue
        path = tests_dir / f"{node.module.split('.')[-1]}.py"
        if not path.is_file():
            continue
        defs = _fixture_defs(_parse(path))
        owned |= {alias.name for alias in node.names if alias.name in defs}
    return owned


@pytest.fixture(scope="module")
def real_closure() -> fixture_closure.FixtureClosure:
    return fixture_closure.build(ROOT)


def test_every_real_database_reaching_test_is_in_the_closure_table(
    real_closure: fixture_closure.FixtureClosure,
) -> None:
    closure = real_closure
    expected = _independent_database_nodeids(ROOT)
    actual = set(closure.tests_by_fixture["database"])
    assert expected, "the independent database probe found no tests"
    assert expected <= actual, sorted(expected - actual)[:20]
    assert len(actual) > 700
    assert closure.problems == ()
    assert closure.shadows == ()


def test_every_real_conftest_owned_fixture_and_conftest_is_discoverable(
    real_closure: fixture_closure.FixtureClosure,
) -> None:
    closure = real_closure
    owned = _conftest_owned_fixtures(ROOT)
    assert {"database", "client", "stack", "migration_database"} <= owned
    assert owned <= set(closure.fixture_sources)
    assert owned <= set(closure.tests_by_fixture)
    conftests = sorted(
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("conftest.py")
        if not any(
            part in {".git", ".venv", "node_modules", "harness-local"} for part in path.parts
        )
    )
    assert set(conftests) == set(closure.conftests)
    assert "backend/tests/fixtures_db.py" in closure.fixture_modules
    assert "backend/tests/db_urls.py" in closure.fixture_modules
    assert "backend/tests/db_workers.py" in closure.fixture_modules


def test_real_guard_fires_on_a_new_fixture_module_and_nested_conftest_shadow(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _write(
        root,
        "pyproject.toml",
        '[tool.tdt.visibility]\npath_roots = ["backend/", ""]\nscan_roots = ["backend"]\n',
    )
    _write(
        root,
        "backend/tests/conftest.py",
        "from tests.base_fixtures import base\n",
    )
    _write(
        root,
        "backend/tests/base_fixtures.py",
        "import pytest\n\n" + "@pytest.fixture()\n" + "def base():\n" + "    return 1\n",
    )
    _write(
        root,
        "backend/tests/sub/conftest.py",
        "import pytest\n\n" + "@pytest.fixture()\n" + "def base():\n" + "    return 2\n",
    )
    _write(root, "backend/tests/test_base.py", "def test_base(base):\n    assert base\n")
    closure = fixture_closure.build(root)
    assert "backend/tests/base_fixtures.py" in closure.fixture_modules
    assert closure.tests_by_fixture["base"] == ("backend/tests/test_base.py::test_base",)
    assert any("sub/conftest.py" in shadow for shadow in closure.shadows)


def test_declared_guard_edges_select_both_selectors_for_fixture_owner_changes() -> None:
    edges = selector_closure.data_edges(ROOT)
    required = {
        "backend/tests/test_database_urls.py",
        "backend/tests/test_setup_no_docker.py",
        "backend/tests/test_test_database_head_guard.py",
        "backend/tests/test_test_architecture.py",
        "backend/tests/test_the_suite_can_fail.py",
        "harness/tests/test_no_docker_ci.py",
        "tools/test_visibility/tests/test_visibility_fixture_closure.py",
        "tools/test_visibility/tests/test_visibility_fixture_closure_guard.py",
    }
    for changed in (
        "backend/tests/conftest.py",
        "backend/tests/fixtures_db.py",
        "backend/tests/db_urls.py",
        "backend/tests/db_workers.py",
    ):
        matched = selector_data.matching_edges(changed, edges)
        selected = {test for edge in matched for test in edge.tests}
        assert required <= selected, (changed, sorted(required - selected))


def test_cli_parse_accepts_fixture_closure_preview_flag() -> None:
    usage = "usage"
    assert selector_command._parse(["--base", "HEAD"], usage) == (
        "HEAD",
        None,
        "local",
        False,
        False,
        False,
        None,
    )
    preview = selector_command._parse(["--base", "HEAD", "--fixture-closure-preview"], usage)
    assert preview == ("HEAD", None, "local", False, False, True, None)
    manifest = selector_command._parse(["--base", "HEAD", "--collection-manifest", "m.json"], usage)
    assert manifest == ("HEAD", None, "local", False, False, False, "m.json")


def test_shadow_selection_preview_flag_is_off_by_default_and_narrows_when_on(
    tmp_path: Path, monkeypatch
) -> None:
    from selector_fixture import _commit, _head, _seed_lake

    from tools.test_visibility import lake

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    root, _ = _repo(tmp_path)
    _write(
        root,
        "backend/tests/conftest.py",
        "from tests.fixtures_db import database\n",
    )
    _write(
        root,
        "backend/tests/fixtures_db.py",
        "import pytest\n\n" + "@pytest.fixture()\n" + "def database():\n" + "    return 1\n",
    )
    _write(
        root,
        "backend/tests/test_db_alpha.py",
        "def test_uses_db(database):\n    assert database\n",
    )
    _write(root, "backend/tests/test_plain_beta.py", "def test_pure():\n    assert True\n")
    base = _commit(root, "fixture base")

    def mutate(path: Path) -> None:
        text = path.joinpath("backend/tests/fixtures_db.py").read_text(encoding="utf-8")
        path.joinpath("backend/tests/fixtures_db.py").write_text(
            text.replace("return 1", "return 3"), encoding="utf-8"
        )

    head = _head(root, mutate)
    conn = lake.connect()
    try:
        _seed_lake(conn)
        off = selector.select_tests(conn, base, head_sha=head, root=root)
        on = selector.select_tests(
            conn, base, head_sha=head, root=root, fixture_closure_preview=True
        )
    finally:
        conn.close()
    db_nodeid = "backend/tests/test_db_alpha.py::test_uses_db"
    pure_nodeid = "backend/tests/test_plain_beta.py::test_pure"
    assert db_nodeid not in off.nodeids()
    assert db_nodeid in on.nodeids()
    assert pure_nodeid not in on.nodeids()
    assert any(
        reason.startswith("fixture-closure:backend/tests/fixtures_db.py")
        for reason in on.selected[db_nodeid]
    )
    assert "fixture_closure_nodeids" in on.stats
    assert "fixture_closure_nodeids" not in off.stats
