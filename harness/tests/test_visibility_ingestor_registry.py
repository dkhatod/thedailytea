"""The ingestor registry dispatches by runner kind and falls back to the generic fold."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, lake_ingest  # noqa: E402


def query_one(conn, sql: str):
    return conn.execute(sql).fetchone()


def test_ingestor_registry_dispatch_and_default(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    assert lake_ingest.INGESTORS["generic"] is lake_ingest.ingest_events_run
    assert lake_ingest._runner_key({}) == "generic"
    assert lake_ingest._runner_key({"runner": "vitest"}) == "vitest"

    seen: list[tuple[str, dict]] = []

    def fake_ingestor(run_dir, manifest, conn):
        seen.append((run_dir.name, manifest))
        conn.execute(
            "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
            " VALUES (?, 'custom', 7, 'custom-ok', 0, 0, 0, 0)",
            [manifest["run"]],
        )
        return manifest["run"]

    monkeypatch.setitem(lake_ingest.INGESTORS, "custom", fake_ingestor)
    run_dir = tmp_path / "custom-run"
    run_dir.mkdir()
    (run_dir / "manifest.json").write_text(
        json.dumps({"run": "custom-1", "runner": "custom"}), encoding="utf-8"
    )
    assert lake.ingest_run(run_dir) == "custom-1"
    assert [name for name, _manifest in seen] == ["custom-run"]
    conn = lake.connect(read_only=True)
    try:
        assert query_one(conn, "SELECT stage, verdict, exit_code FROM runs") == (
            "custom",
            "custom-ok",
            7,
        )
    finally:
        conn.close()
