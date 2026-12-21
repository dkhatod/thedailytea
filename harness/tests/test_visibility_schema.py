"""One manifest owns the lake's tables, and a version a reader cannot read is refused.

The lake's shape used to exist in three hand-mirrored copies: the DDL in `lake.SCHEMA`,
`federation._MERGE_TABLES` and `lake_ingest._RUN_DELETE_SQL`/`_RUN_DELETE_IN_SQL`, each one
annotated "mirrors the SCHEMA above" — and `tdt_test_visibility/__init__.py` declared
`SCHEMA = 1`, read by nothing and colliding by name with the DDL tuple. Three copies cannot
disagree the way a test can see.

`schema.TABLES` is the owner now. The first test adds ONE table to it and requires the DDL,
the federation merge and the per-run delete to follow without editing a second file: an entry
that reached only two of the three behaviours is the defect this file exists to catch. The other
two pin the version gate in both directions — a lake written by a newer tool is refused with both
numbers named, and a lake from before the version row existed still merges, because merging an
older lake is what federation is for.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports, schema  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_run = _seedutil.insert_run


def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> Path:
    """Point VISIBILITY_HOME at tmp_path/<name>/runs; the lake sits beside it."""
    runs = tmp_path / name / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(runs))
    return runs


def _lake_file(tmp_path: Path, name: str) -> Path:
    return tmp_path / name / "visibility.duckdb"


#: A table the repo does not have. If adding this to the manifest is not enough, the test says which
#: of the three behaviours did not follow.
PROBE = schema.Table(
    name="probe_rows",
    ddl=(
        "CREATE TABLE IF NOT EXISTS probe_rows (run_id VARCHAR, label VARCHAR,"
        " PRIMARY KEY (run_id, label))"
    ),
    pk=("run_id", "label"),
    travels=True,
    per_run=True,
)


def test_one_manifest_entry_reaches_ddl_merge_and_the_per_run_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(schema, "TABLES", (*schema.TABLES, PROBE))
    _home(tmp_path, monkeypatch, "target")
    conn = lake.connect()
    try:
        # 1. the DDL: the table exists because a writable connect reads the manifest, not a constant
        assert _columns(conn, "probe_rows") == ["run_id", "label"]

        # 2. the merge: a source lake's row travels because `travels=True` is in the manifest
        source = _source_lake(tmp_path, monkeypatch, "source", version=schema.SCHEMA_VERSION)
        _home(tmp_path, monkeypatch, "target")
        merged = lake.merge_lake_file(source, conn=conn)
        assert merged["probe_rows"] == 1

        # 3. the per-run delete: prune removes the old run's rows from a table it has never heard of
        insert_run(conn, run_id="old", started_at="2020-01-01T00:00:00", verdict="green")
        insert_run(conn, run_id="new", started_at="2030-01-01T00:00:00", verdict="green")
        conn.execute(
            "INSERT INTO probe_rows VALUES ('old', 'a'), ('new', 'b')",
        )
        pruned = lake.prune_lake(conn, keep_runs=0, max_age_days=90)
        assert pruned >= 1, "nothing was pruned, so the delete below proves nothing"
        kept = conn.execute("SELECT run_id FROM probe_rows ORDER BY run_id").fetchall()
        assert kept == [("new",)], "the per-run delete did not reach the manifest's new table"
    finally:
        conn.close()


def test_a_lake_written_by_a_newer_tool_is_refused_naming_both_versions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    newer = schema.SCHEMA_VERSION + 1
    source = _source_lake(tmp_path, monkeypatch, "source", version=newer)
    _home(tmp_path, monkeypatch, "target")
    conn = lake.connect()
    try:
        before = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        with pytest.raises(schema.LakeVersionError) as caught:
            lake.merge_lake_file(source, conn=conn)
        message = str(caught.value)
        assert str(newer) in message and str(schema.SCHEMA_VERSION) in message, (
            f"a refusal must name both versions, got: {message}"
        )
        after = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        assert after == before, "a refused merge must write nothing"
    finally:
        conn.close()


def test_a_lake_from_before_the_version_row_still_merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy lakes have no `lake_meta`; merging an older lake is federation's whole purpose."""
    source = _source_lake(tmp_path, monkeypatch, "source", version=None)
    _home(tmp_path, monkeypatch, "target")
    conn = lake.connect()
    try:
        assert lake.merge_lake_file(source, conn=conn)["runs"] == 1
    finally:
        conn.close()


def test_the_package_no_longer_declares_a_second_schema_version() -> None:
    """`__init__.SCHEMA = 1` was read by nothing and shadowed `lake.SCHEMA` by name."""
    import tdt_test_visibility as package

    assert not hasattr(package, "SCHEMA"), "one owner: `schema.SCHEMA_VERSION` and `schema.TABLES`"


def _columns(conn, table: str) -> list[str]:
    cursor = conn.execute(f"SELECT * FROM {table} LIMIT 0")  # noqa: S608 - test-local literal
    return [found[0] for found in cursor.description or []]


def _source_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, *, version: int | None
) -> Path:
    """A real lake file on disk: one run, one probe row, and (optionally) a version stamp."""
    _home(tmp_path, monkeypatch, name)
    conn = lake.connect()
    try:
        for statement in schema.statements():
            conn.execute(statement)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS probe_rows (run_id VARCHAR, label VARCHAR,"
            " PRIMARY KEY (run_id, label))"
        )
        insert_run(conn, run_id="src", started_at="2026-01-01T10:00:00", verdict="green")
        conn.execute("INSERT INTO probe_rows VALUES ('src', 'from-source')")
        if version is None:
            conn.execute("DROP TABLE lake_meta")
        else:
            conn.execute(
                "UPDATE lake_meta SET value = ? WHERE key = 'schema_version'", [str(version)]
            )
    finally:
        conn.close()
    return _lake_file(tmp_path, name)


def test_the_source_fixture_is_readable_by_duckdb_alone(tmp_path: Path, monkeypatch) -> None:
    """The fixture is a real lake, not a mock: open it without this package and read the stamp."""
    source = _source_lake(tmp_path, monkeypatch, "source", version=schema.SCHEMA_VERSION)
    raw = duckdb.connect(str(source), read_only=True)
    try:
        stamp = raw.execute("SELECT value FROM lake_meta WHERE key = 'schema_version'").fetchone()
        assert stamp == (str(schema.SCHEMA_VERSION),)
    finally:
        raw.close()


V2_KNOBS = '{"EDITION_PARAMETER":"on"}'


def _v2_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, *, knobs: str) -> Path:
    """A complete v2 lake: the current shape with env_snapshots.parameters renamed back to
    ``knobs`` and the stamp at 2 -- the layout the pre-rename tool left behind."""
    _home(tmp_path, monkeypatch, name)
    path = _lake_file(tmp_path, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(path))
    try:
        for statement in schema.statements():
            conn.execute(statement)
        conn.execute("ALTER TABLE env_snapshots RENAME COLUMN parameters TO knobs")
        conn.execute("UPDATE lake_meta SET value = '2' WHERE key = 'schema_version'")
        conn.execute(
            "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
            " corpus_present, model_files_present, knobs, extra)"
            " VALUES ('src', '3.13.0', '11.0.0', 'macOS', true, false, ?, '{}')",
            [knobs],
        )
        insert_run(conn, run_id="src", started_at="2026-01-01T10:00:00", verdict="green")
    finally:
        conn.close()
    return path


def test_a_v2_lake_migrates_knobs_to_parameters_never_silently_null(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _v2_lake(tmp_path, monkeypatch, "lake", knobs=V2_KNOBS)
    # Unmigrated, a reader asking for `parameters` is refused loudly, never handed a NULL.
    raw = duckdb.connect(str(path), read_only=True)
    try:
        with pytest.raises(duckdb.BinderException):
            raw.execute("SELECT parameters FROM env_snapshots").fetchall()
    finally:
        raw.close()

    conn = lake.connect()  # a writable connect runs ensure_schema, renaming in place
    try:
        columns = {row[0] for row in conn.execute("DESCRIBE env_snapshots").fetchall()}
        assert "parameters" in columns and "knobs" not in columns
        kept = conn.execute("SELECT parameters FROM env_snapshots WHERE run_id = 'src'").fetchone()
        assert kept == (V2_KNOBS,), "the old row's value must survive the rename"
        stamp = conn.execute("SELECT value FROM lake_meta WHERE key = 'schema_version'").fetchone()
        assert stamp == (str(schema.SCHEMA_VERSION),)
    finally:
        conn.close()

    # The guarded rename is idempotent: a second writable connect neither fails nor renames.
    again = lake.connect()
    try:
        assert "parameters" in {r[0] for r in again.execute("DESCRIBE env_snapshots").fetchall()}
    finally:
        again.close()

    # The ingest path writes the snapshot's parameters into the renamed column.
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "run": "v2-run",
                "runner": "generic",
                "started_at": "2026-01-02T10:00:00Z",
                "finished_at": "2026-01-02T10:01:00Z",
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "snapshot.json").write_text(
        json.dumps(
            {
                "env": {
                    "python_version": "3.13.0",
                    "parameters": {"EDITION_PARAMETER": "on"},
                    "extra": {},
                },
                "git": {"sha": "c" * 40, "branch": "feat/x", "dirty": False},
            }
        ),
        encoding="utf-8",
    )
    assert lake.ingest_run(run_dir) == "v2-run"
    reader = lake.connect(read_only=True)
    try:
        wrote = reader.execute(
            "SELECT parameters FROM env_snapshots WHERE run_id = 'v2-run'"
        ).fetchone()
        assert wrote == (V2_KNOBS,)
    finally:
        reader.close()


def test_a_v2_lake_report_reader_renders_after_the_migration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _v2_lake(tmp_path, monkeypatch, "lake", knobs=V2_KNOBS)
    migrated = lake.connect()
    migrated.close()
    rendered = reports.run_report("parameter-flips")
    assert "Binder" not in rendered and "no lake data yet" not in rendered


def test_merge_from_a_v2_lake_maps_knobs_into_parameters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _v2_lake(tmp_path, monkeypatch, "source", knobs=V2_KNOBS)
    _home(tmp_path, monkeypatch, "target")
    conn = lake.connect()
    try:
        assert "knobs" not in {r[0] for r in conn.execute("DESCRIBE env_snapshots").fetchall()}
        merged = lake.merge_lake_file(source, conn=conn)
        assert merged["env_snapshots"] == 1
        row = conn.execute("SELECT parameters FROM env_snapshots WHERE run_id = 'src'").fetchone()
        assert row == (V2_KNOBS,), "old source knobs must land in parameters, never NULL"
    finally:
        conn.close()
