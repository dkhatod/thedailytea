import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE)]

import selector_fixture as sf  # noqa: E402

from tools.test_visibility import selector  # noqa: E402


def _selection(tmp_path: Path, pr: str):
    root, base = sf._repo(tmp_path)
    conn = sf._conn()
    sf._seed_lake(conn)
    walk = "backend/app/composition/walk.py"
    head = sf._head(root, lambda r: sf._rewrite_lines(r / walk, 100, 120))
    return conn, selector.record_selection(conn, sf._select(conn, root, base, head), pr), head


def _truth(conn, head: str) -> None:
    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    sf._seed_run(conn, "truth-1", later, verdict="red", stage="land-suite")
    sf._snapshot_at(conn, "truth-1", head)
    sf._seed_result(conn, "truth-1", sf.API, "failed", "sigNEW")


def test_base_equal_head_refuses_excusal_and_escapes(tmp_path: Path) -> None:
    conn, run_id, head = _selection(tmp_path, "47")
    conn.execute("UPDATE selection_runs SET base_sha = head_sha WHERE run_id = ?", [run_id])
    _truth(conn, head)
    result = selector.compute_escapes(conn, run_id)
    assert (result["judged"], result["escaped"], result["pre_existing"]) == (True, 1, 0)
    assert result["base_excusal"] == "refused_base_equals_head"
    assert (result["base_sha"], result["head_sha"]) == (head, head)
    assert result["mode"] == "coverage" and result["selected"] > 0


def test_missing_base_is_explicit_unknown_and_escapes(tmp_path: Path) -> None:
    conn, run_id, head = _selection(tmp_path, "48")
    conn.execute("UPDATE selection_runs SET base_sha = NULL WHERE run_id = ?", [run_id])
    _truth(conn, head)
    result = selector.compute_escapes(conn, run_id)
    assert (result["escaped"], result["pre_existing"]) == (1, 0)
    assert result["base_excusal"] == "unknown_missing_base_sha"
    assert result["base_sha"] is None
