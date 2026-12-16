"""Job spans keep one row per (job, stage, source): concurrent sources must not collide.

A daily issue refreshes 16 sources concurrently; two ending `fetch` in the same
millisecond are distinct rows. The lake's `spans` primary key therefore carries
`source_id` (SCHEMA_VERSION 4), an existing v3 lake is rebuilt in place with
NULL source_ids coalesced to '', and a 0-row `compose-stages` page says why it
is empty instead of printing only "0 rows matched".
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports, schema  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
seed_conn = _seedutil.seed_conn


def test_two_sources_ending_one_stage_in_the_same_ms_are_two_rows(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    perf = tmp_path / "perf"
    perf.mkdir()
    segment = duckdb.connect(str(perf / "a000000000000001.duckdb"))
    segment.execute(
        "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT,"
        " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT)"
    )
    segment.executemany(
        "INSERT INTO spans VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("7", "fetch", 11, "ok", "11111111-1111-4111-8111-111111111111", 1000),
            ("7", "fetch", 12, "ok", "22222222-2222-4222-8222-222222222222", 1000),
            ("7", "compose", 30, "ok", None, 1000),
        ],
    )
    segment.close()
    conn = lake.connect()
    try:
        assert lake.sync_spans(conn, perf) == 3
        rows = conn.execute(
            "SELECT stage, source_id FROM spans WHERE job_id = '7' ORDER BY stage, source_id"
        ).fetchall()
    finally:
        conn.close()
    assert rows == [
        ("compose", ""),
        ("fetch", "11111111-1111-4111-8111-111111111111"),
        ("fetch", "22222222-2222-4222-8222-222222222222"),
    ]


def test_a_v3_lake_rebuilds_spans_with_source_id_and_keeps_rows(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    path = tmp_path / "visibility.duckdb"
    raw = duckdb.connect(str(path))
    raw.execute(
        "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT,"
        " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT,"
        " PRIMARY KEY (job_id, stage, ended_unix_ms))"
    )
    raw.execute("CREATE TABLE lake_meta (key VARCHAR PRIMARY KEY, value VARCHAR)")
    raw.execute("INSERT INTO lake_meta VALUES ('schema_version', '3')")
    raw.execute("INSERT INTO spans VALUES ('7', 'compose', 30, 'ok', NULL, 1000)")
    raw.close()

    conn = lake.connect()
    try:
        columns = conn.execute(
            "SELECT column_name FROM information_schema.columns"
            " WHERE table_name = 'spans' ORDER BY column_name"
        ).fetchall()
        assert [row[0] for row in columns] == [
            "duration_ms",
            "ended_unix_ms",
            "job_id",
            "outcome",
            "source_id",
            "stage",
        ]
        rows = conn.execute("SELECT job_id, stage, source_id FROM spans").fetchall()
        stamp = conn.execute("SELECT value FROM lake_meta WHERE key = 'schema_version'").fetchone()
    finally:
        conn.close()
    assert rows == [("7", "compose", "")]
    assert stamp == (str(schema.SCHEMA_VERSION),)


def test_compose_stages_empty_page_says_it_is_not_measured(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report("compose-stages", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert reports.EMPTY_NOTES["compose-stages"] in md
    assert "TDT_TELEMETRY" in md


def test_spans_directory_env_fallback_names_only_tdt_telemetry_dir(
    tmp_path: Path, monkeypatch
) -> None:
    """One env name: `TDT_TELEMETRY_DIR`; the dropped legacy names fall back to the default."""
    monkeypatch.delenv("TDT_TELEMETRY_DIR", raising=False)
    monkeypatch.setenv("TDT_PERFORMANCE_DIR", str(tmp_path / "legacy-tdt"))
    monkeypatch.setenv("PERFORMANCE_DIR", str(tmp_path / "legacy-bare"))
    assert lake._performance_dir(None) == ROOT / "harness-local" / "performance"
    monkeypatch.setenv("TDT_TELEMETRY_DIR", str(tmp_path / "telemetry"))
    assert lake._performance_dir(None) == tmp_path / "telemetry"
