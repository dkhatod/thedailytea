"""The landing's shadow selection and its escape join, through the real observer.

Split from test_land_check.py when the whole-suite receipt change found the file over its
700-line ceiling: the selection/escape tests carry their own temp repo and lake helpers.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    impact_numbers,
)


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n'
        "\n[tool.tdt.seam_checks]\n",
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _lake(path: Path):
    """Read-only connection to a temp lake the test built (duckdb is a project dependency)."""
    import duckdb

    return duckdb.connect(str(path), read_only=True)


def test_the_landing_records_its_shadow_selection_at_the_head_sha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`BASE=<tip>` records one `selection_runs` row at the tree's head sha before the suite:
    `escape_report` can then join the truth run to a selection with no federation."""
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "head")
    head = land_check.head_sha(root)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))

    code, detail = land_check.record_selection(base, root)
    assert code == 0, detail
    assert head[:12] in detail and "mode=" in detail, detail
    conn = _lake(tmp_path / "vis" / "visibility.duckdb")
    try:
        rows = conn.execute("SELECT pr, head_sha, mode FROM selection_runs").fetchall()
    finally:
        conn.close()
    assert len(rows) == 1, rows
    pr, head_sha, mode = rows[0]
    assert pr == head and head_sha == head
    assert mode in ("coverage", "fallback", "all"), mode
    capsys.readouterr()


def _landing_repo(tmp: Path, tests_source: str) -> tuple[Path, str]:
    """A temp repo whose base commit holds `tests_source`; HEAD changes `a.py` only."""
    root = tmp / "repo"
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n'
        "\n[tool.tdt.seam_checks]\n",
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
    for path in land_check.SUITE_PATHS:
        (root / path).mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "tests" / "test_probe.py").write_text(tests_source, encoding="utf-8")
    for area in ("backend", "harness"):
        (root / area / "tests").mkdir(parents=True, exist_ok=True)
        (root / area / "tests" / f"test_{area}_ok.py").write_text(
            f"def test_{area}_ok():\n    assert True\n", encoding="utf-8"
        )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    ledger = land_obligations.load()
    assert ledger is not None
    exits = {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, exits, corpus_on_tree=False)
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "head")
    return root, base


@pytest.mark.parametrize(
    ("tests_source", "expected_code", "judged", "pairs", "escaped"),
    [
        ("def test_ok():\n    assert True\n", 0, 0, 0, 0),
        ("def test_blind():\n    assert False\n", 1, 1, 1, 1),
    ],
)
def test_run_suite_with_base_records_the_selection_and_escape_report_scores_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tests_source: str,
    expected_code: int,
    judged: int,
    pairs: int,
    escaped: int,
) -> None:
    """End to end through the real observer: `run_suite(root, base=base)` records one
    `selection_runs` row at the head sha and prints the selection line; `escape_report` then
    joins the landing's truth run to that selection — a green truth run judges zero pairs, a
    red truth run whose failing test the selection missed scores one escaped pair."""
    root, base = _landing_repo(tmp_path, tests_source)
    head = land_check.head_sha(root)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)

    assert land_check.run_suite(root=root, base=base[:9]) == expected_code
    out = capsys.readouterr().out
    assert "land-suite: selection · exit 0 · recorded mode=" in out, out
    assert f"nodeid(s) at {head[:12]}" in out and "source=collection_manifest" in out, out
    if expected_code == 0:
        assert (root / land_check.RECEIPT).is_file()
    else:
        assert not (root / land_check.RECEIPT).exists()

    conn = _lake(tmp_path / "vis" / "visibility.duckdb")
    try:
        selections = conn.execute("SELECT pr, head_sha, base_sha FROM selection_runs").fetchall()
        report = impact_numbers.escape_report(conn)
    finally:
        conn.close()
    assert selections == [(head, head, base)], selections
    assert (report["selections"], report["judged"], report["pairs"], report["escaped"]) == (
        1,
        judged,
        pairs,
        escaped,
    ), report


def test_missing_or_non_sha_base_is_exit_2_not_measured(capsys: pytest.CaptureFixture[str]) -> None:
    assert land_check.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out
    assert land_check.main(["--base", "origin/main"]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_run_suite_refuses_a_base_that_is_not_a_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    assert land_check.run_suite(root=root, base="origin/main") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "origin/main" in out, out


def test_make_land_suite_forwards_an_explicit_base_and_ignores_an_empty_one() -> None:
    root = SCRIPTS.parent
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"BASE", "MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    }
    explicit = proc.run(("make", "-n", "land-suite", "BASE=abc1234"), cwd=root, timeout=60, env=env)
    assert explicit.code == 0, explicit.stderr
    assert "scripts/land_check.py --suite --base 'abc1234'" in explicit.stdout, explicit.stdout
    for command in (("make", "-n", "land-suite"), ("make", "-n", "land-suite", "BASE=")):
        ran = proc.run(command, cwd=root, timeout=60, env=env)
        assert ran.code == 0, ran.stderr
        assert "scripts/land_check.py --suite" in ran.stdout, ran.stdout
        assert "--base" not in ran.stdout, ran.stdout
