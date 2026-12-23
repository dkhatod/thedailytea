"""`make escape-rate --json` is one JSON object on every answer: no prose line before it.

Split from `test_escape_rate.py` so the scoring tests keep their size: this file owns the
output discipline — the no-lake, empty-lake, unjudged-selection and missing `--from` paths all
parse with `json.loads(stdout)`, while the human page still prints `NOT MEASURED` prose.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
TOOL_DIR = ROOT / "harness" / "bin"
for _path in (str(ROOT), str(SCRIPTS), str(TOOL_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import escape_rate  # noqa: E402  # pyrefly: ignore[missing-import]


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = escape_rate.main(list(argv))
    return code, capsys.readouterr().out


def _seed_one_selection(path: Path) -> None:
    """One `selection_runs` row and no truth run, in a lake whose schema is already built."""
    import duckdb

    conn = duckdb.connect(str(path))
    try:
        conn.execute(
            "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                "sel-1",
                "42",
                "b" * 40,
                "a" * 40,
                ["scripts/tests/test_selected.py::test_selected"],
                ["direct"],
                ["scripts/tests/test_selected.py"],
                "coverage",
                None,
                None,
                "2026-12-16 12:00:00",
            ],
        )
    finally:
        conn.close()


def test_json_with_no_lake_prints_one_parseable_object(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "empty" / "runs"))
    code, out = _run(capsys, "--json")
    assert code == 0
    data = json.loads(out)
    assert data["last"] == 20 and data["landings"] == []
    assert (data["report"]["selections"], data["report"]["judged"]) == (0, 0)
    assert data["lake"].endswith("visibility.duckdb")


def test_json_with_an_empty_lake_and_with_an_unjudged_selection_parses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home / "runs"))
    from tools.test_visibility import lake

    lake.connect().close()
    code, out = _run(capsys, "--json")
    assert code == 0
    assert json.loads(out)["landings"] == []

    _seed_one_selection(home / "visibility.duckdb")
    code, out = _run(capsys, "--json")
    assert code == 0
    data = json.loads(out)
    assert data["report"]["selections"] == 1 and data["report"]["judged"] == 0
    assert [row["run_id"] for row in data["landings"]] == ["sel-1"]
    assert data["landings"][0]["judged"] is False


def test_json_with_a_missing_from_lake_prints_no_prose_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.duckdb"
    code, out = _run(capsys, "--json", "--from", str(missing))
    assert code == 0
    data = json.loads(out)
    assert data["landings"] == [] and data["report"] is None
    assert "missing.duckdb" in data["lake"]

    code, out = _run(capsys, "--from", str(missing))
    assert code == 0 and out.startswith("escape-rate: NOT MEASURED — ") and "missing.duckdb" in out
