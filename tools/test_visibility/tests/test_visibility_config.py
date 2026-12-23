"""Configuration, injection and harness-boundary contracts for the product visibility tool."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
PACKAGE = TOOL_DIR / "test_visibility"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import binding, config, proc, route_map, selector_closure  # noqa: E402


def _write(root: Path, body: str) -> None:
    (root / "pyproject.toml").write_text(body, encoding="utf-8")


def test_missing_project_config_names_the_pyproject_path(tmp_path: Path) -> None:
    with pytest.raises(config.ConfigError, match=r"pyproject\.toml"):
        config.path_roots(tmp_path)


def test_malformed_project_config_refuses_with_the_path(tmp_path: Path) -> None:
    _write(tmp_path, "[tool.tdt.visibility\n")
    with pytest.raises(config.ConfigError, match=r"pyproject\.toml"):
        config.scan_roots(tmp_path)


def test_missing_visibility_table_refuses(tmp_path: Path) -> None:
    _write(tmp_path, "[tool.tdt.seam_checks]\n")
    with pytest.raises(config.ConfigError, match=r"missing \[tool.tdt.visibility\]"):
        selector_closure.layout_of(tmp_path)


def test_malformed_data_edge_rows_are_refused_by_the_reader(tmp_path: Path) -> None:
    _write(
        tmp_path,
        '[tool.tdt.visibility]\npath_roots = [""]\nscan_roots = ["."]\n'
        '[[tool.tdt.visibility.data_edges]]\nglob = "x"\ntests = "not-a-list"\n'
        'why = "malformed"\n',
    )
    with pytest.raises(config.ConfigError, match="list of tests"):
        selector_closure.data_edges(tmp_path)
    problems = config.edge_row_problems(tmp_path)
    assert any("list of tests" in line and "pyproject.toml" in line for line in problems)


def test_config_only_second_consumer_builds_a_layout_and_edges(tmp_path: Path) -> None:
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "lonely.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "lib" / "uses.py").write_text("from lonely import x\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "data.json").write_text("{}\n", encoding="utf-8")
    _write(
        tmp_path,
        '[tool.tdt.visibility]\npath_roots = ["lib/", ""]\nscan_roots = ["lib"]\n'
        '[[tool.tdt.visibility.data_edges]]\nglob = "tests/data.json"\n'
        'tests = ["tests/test_data.py"]\nwhy = "opened by path"\n'
        "[tool.tdt.seam_checks]\n",
    )
    graph = selector_closure.ModuleGraph(tmp_path)
    assert graph.layout.path_roots == ("lib/", "")
    assert graph.layout.scan_roots == ("lib",)
    assert graph.fan_in("lib/lonely.py") == ["lib/uses.py"]
    edges = selector_closure.data_edges(tmp_path)
    assert edges[0].glob == "tests/data.json"
    assert edges[0].tests == ("tests/test_data.py",)
    layout = selector_closure.layout_of(tmp_path)
    assert layout == selector_closure.Layout(("lib/", ""), ("lib",))


def test_route_map_settings_ignore_ambient_database_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    ci_url = "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea"
    monkeypatch.setenv("DATABASE_URL", ci_url)
    monkeypatch.setenv("DATABASE_DIRECT_URL", ci_url)
    settings = route_map._app_settings()
    assert str(settings.database_url) == route_map.DEAD_URL


def test_route_map_accepts_an_injected_app_factory() -> None:
    sentinel = object()
    seen: list[Path] = []

    def factory(root: Path) -> object:
        seen.append(root)
        return sentinel

    assert route_map.load_app(ROOT, app_factory=factory) is sentinel
    assert seen == [ROOT]


def test_plugin_injection_uses_the_product_package_path(tmp_path: Path) -> None:
    info = binding.inspect_command(["pytest", "-q"], tmp_path / "junit.xml", runner="pytest")
    assert "-p" in info.injected_command
    index = info.injected_command.index("-p")
    assert info.injected_command[index + 1] == "tools.test_visibility.pytest_plugin"


def test_caller_may_not_disable_the_product_plugin(tmp_path: Path) -> None:
    with pytest.raises(binding.CommandShapeError):
        binding.inspect_command(
            ["pytest", "-p", "no:tools.test_visibility"], tmp_path / "junit.xml", runner="pytest"
        )


def test_cli_affected_refuses_a_missing_config_with_exit_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert proc.run(["git", "init", "-q"], cwd=repo).ok
    assert proc.run(["git", "config", "user.email", "t@example.test"], cwd=repo).ok
    assert proc.run(["git", "config", "user.name", "t"], cwd=repo).ok
    (repo / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    assert proc.run(["git", "add", "-A"], cwd=repo).ok
    assert proc.run(["git", "commit", "-qm", "base"], cwd=repo).ok
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.chdir(repo)
    from tools.test_visibility import cli, lake

    lake.connect().close()
    code = cli.main(["affected", "--base", "HEAD"])
    captured = capsys.readouterr()
    assert code == 2
    assert str(repo / "pyproject.toml") in captured.err


def test_the_package_has_no_harness_imports() -> None:
    for path in sorted(PACKAGE.rglob("*.py")):
        if "tests" in path.relative_to(PACKAGE).parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            offenders = [name for name in names if name == "harness" or name.startswith("harness.")]
            assert not offenders, f"{path.relative_to(PACKAGE)} imports {offenders}"
