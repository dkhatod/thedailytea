"""Shadow selector's declared data-edge channel: read by path, not imported.

The data-edge rows are the same ``pyproject.toml [[tool.tdt.visibility.data_edges]]``
rows ``scripts/impact.py`` reads. These tests pin that a changed data file or a
changed global source tree selects the declared test nodeid in coverage and
fallback modes, while the same tree without the row selects nothing for that
path (negative control) -- no hidden widening, no whole-suite safety valve.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from selector_fixture import (  # noqa: E402
    CONTRACT,
    FILES,
    WALK,
    _commit,
    _conn,
    _head,
    _repo,
    _rewrite_lines,
    _seed_lake,
    _select,
    insert_result,
    insert_run,
)

CENSUS_TEST = "backend/tests/test_reason_coverage.py"
CENSUS_NODEID = f"{CENSUS_TEST}::test_census_scans_the_tree"
CENSUS_SOURCE = (
    "def test_census_scans_the_tree():\n"
    '    assert (Path(__file__).resolve().parents[2] / "backend/app").is_dir()\n'
)
EDGE = (
    "[[tool.tdt.visibility.data_edges]]\n"
    'glob = "backend/app/**"\n'
    'tests = ["backend/tests/test_reason_coverage.py"]\n'
    'why = "global census test reads backend/app by path"\n'
)
DATA_EDGE = (
    "[[tool.tdt.visibility.data_edges]]\n"
    'glob = "evidence/census.json"\n'
    'tests = ["backend/tests/test_reason_coverage.py"]\n'
    'why = "the test opens this data file by path"\n'
)
ORIGINAL_PYPROJECT = (
    "[tool.tdt.visibility]\n"
    'path_roots = ["backend/", ""]\n'
    'scan_roots = ["backend"]\n\n'
    "[tool.tdt.seam_checks]\n"
    f'"backend/app/composition/" = ["uv run pytest {CONTRACT} -q --durations=10"]\n'
)


def _seed_extra(conn: Any, count: int = 8) -> None:
    """Dilute the universe so a valid selection stays below the 60% safety valve."""
    start = datetime(2026, 2, 1)
    for index in range(count):
        run_id = f"extra-{index}"
        started = start + timedelta(minutes=index)
        insert_run(
            conn,
            run_id=run_id,
            started_at=started,
            finished_at=started,
            stage="verify",
            exit_code=0,
            verdict="green",
            passed=1,
            failed=0,
            skipped=0,
            xfail=0,
            host="test-host",
        )
        insert_result(
            conn,
            run_id=run_id,
            nodeid=f"backend/tests/test_extra.py::test_extra_{index}",
            file="backend/tests/test_extra.py",
            line=1,
            outcome="passed",
            reason_code=None,
            signature=None,
            setup_ms=1,
            call_ms=1,
            teardown_ms=1,
            total_ms=3,
            attempt=1,
            skip_reason=None,
        )


def _repo_with_census(tmp_path: Path, *, edge: bool) -> tuple[Path, str]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    root, _ = _repo(tmp_path)
    target = root / CENSUS_TEST
    target.write_text("from pathlib import Path\n\n" + CENSUS_SOURCE, encoding="utf-8")
    if edge:
        (root / "pyproject.toml").write_text(ORIGINAL_PYPROJECT + EDGE, encoding="utf-8")
    return root, _commit(root, "base with census test")


def _mutate_app(root: Path) -> None:
    _rewrite_lines(root / "backend/app/composition/walk.py", 100, 120)


def test_declared_app_edge_selects_global_census_under_coverage(tmp_path: Path) -> None:
    without, base = _repo_with_census(tmp_path / "without", edge=False)
    conn = _conn()
    _seed_lake(conn)
    _seed_extra(conn)
    head = _head(without, _mutate_app)
    missed = _select(conn, without, base, head)
    assert missed.mode == "coverage"
    assert WALK in missed.nodeids()
    assert CENSUS_NODEID not in missed.nodeids()
    assert missed.stats["data_edge_files"] == 0
    assert missed.stats["data_edge_nodeids"] == 0
    assert [n for n in missed.nodeids() if n not in FILES] == []

    with_edge, base = _repo_with_census(tmp_path / "with", edge=True)
    conn = _conn()
    _seed_lake(conn)
    _seed_extra(conn)
    head = _head(with_edge, _mutate_app)
    found = _select(conn, with_edge, base, head)
    assert found.mode == "coverage"
    assert CENSUS_NODEID in found.nodeids()
    assert "data-edge:backend/app/**" in found.selected[CENSUS_NODEID]
    assert found.stats["data_edge_files"] == 1
    assert found.stats["data_edge_nodeids"] == 1
    assert found.stats["data_edge_discovered"] == 1
    assert found.stats["universe"] == 13
    assert found.stats["safety_valve"] is False


def test_declared_data_file_edge_selects_the_test_that_opens_it(tmp_path: Path) -> None:
    def mutate(root: Path) -> None:
        path = root / "evidence/census.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"counts": {"universe": 2}}\n', encoding="utf-8")

    (tmp_path / "without").mkdir()
    (tmp_path / "with").mkdir()
    without, base = _repo(tmp_path / "without")
    conn = _conn()
    _seed_lake(conn)
    missed = _select(conn, without, base, _head(without, mutate))
    assert missed.stats["data_edge_files"] == 0
    assert [n for n in missed.nodeids() if n not in FILES] == []

    with_edge, base = _repo(tmp_path / "with")
    (with_edge / CENSUS_TEST).write_text(
        "from pathlib import Path\n\n" + CENSUS_SOURCE, encoding="utf-8"
    )
    (with_edge / "pyproject.toml").write_text(ORIGINAL_PYPROJECT + DATA_EDGE, encoding="utf-8")
    base = _commit(with_edge, "base with data edge")
    conn = _conn()
    _seed_lake(conn)
    found = _select(conn, with_edge, base, _head(with_edge, mutate))
    assert CENSUS_NODEID in found.nodeids()
    assert "data-edge:evidence/census.json" in found.selected[CENSUS_NODEID]
    assert found.stats["data_edge_files"] == 1
    assert found.mode in ("coverage", "fallback")


def test_a_deleted_declared_data_file_still_selects_its_test(tmp_path: Path) -> None:
    root, _ = _repo(tmp_path)
    (root / CENSUS_TEST).write_text(
        "from pathlib import Path\n\n" + CENSUS_SOURCE, encoding="utf-8"
    )
    data = root / "evidence/census.json"
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text('{"counts": {}}\n', encoding="utf-8")
    (root / "pyproject.toml").write_text(ORIGINAL_PYPROJECT + DATA_EDGE, encoding="utf-8")
    base = _commit(root, "base with data file")

    def delete(r: Path) -> None:
        (r / "evidence/census.json").unlink()

    conn = _conn()
    _seed_lake(conn)
    found = _select(conn, root, base, _head(root, delete))
    assert CENSUS_NODEID in found.nodeids()
    assert "data-edge:evidence/census.json" in found.selected[CENSUS_NODEID]
