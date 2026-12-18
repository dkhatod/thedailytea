"""Telemetry is on by default: a real private directory, a master switch, and kinds.

The recorder exists to answer "what is slow, and did this change make it
worse?" from data. Owner ruling (16 Dec): telemetry is default ON — the store
holds job spans (`jobs`), HTTP request spans (`http`) and resource samples
(`resources`), so the setting is `telemetry_dir`, the master switch is
`TDT_TELEMETRY`, and `TDT_TELEMETRY_KINDS` narrows what is written.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import duckdb
import pytest
from pydantic import ValidationError

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.config_telemetry import DEFAULT_TELEMETRY_DIR
from app.telemetry import PerformanceRecorder
from app.telemetry_cli import query_report
from app.telemetry_kinds import KIND_TABLES, parse_kinds
from app.worker import _Job, _run_ingest

VALID_KEY = "k" * MIN_SECRETS_KEY_BYTES
VALID_URL = "postgresql://user:pw@localhost:5432/dailytea"


def make_settings(**overrides: object) -> Settings:
    base: dict = {"database_url": VALID_URL, "secrets_key": VALID_KEY}
    base.update(overrides)
    return Settings(**base)


def _wait_for_spans(socket_path: Path, job_id: str, count: int) -> dict:
    deadline = 0
    result: dict = {}
    while deadline < 250:
        try:
            result = query_report(socket_path, job_id)
        except OSError:
            result = {}
        if len(result.get("spans", [])) >= count:
            return result
        import time

        time.sleep(0.02)
        deadline += 2
    raise AssertionError(f"expected {count} spans for job {job_id}, got {result!r}")


def _table_counts(directory: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    for path in sorted(directory.glob("*.duckdb")):
        conn = duckdb.connect(str(path), read_only=True)
        try:
            for table in KIND_TABLES.values():
                try:
                    row = conn.execute(
                        f"SELECT COUNT(*) FROM {table}"  # noqa: S608 -- fixed table names
                    ).fetchone()
                    counts[table] = counts.get(table, 0) + (int(row[0]) if row else 0)
                except duckdb.Error:
                    counts.setdefault(table, 0)
        finally:
            conn.close()
    return counts


# --- Default on -------------------------------------------------------------


def test_default_settings_are_telemetry_on_with_a_real_private_directory() -> None:
    """The default is ON with the lake's own directory: non-empty, private, writable."""
    settings = make_settings()
    assert settings.telemetry is True
    assert settings.telemetry_on is True
    assert settings.telemetry_kinds == ""
    directory = Path(settings.telemetry_dir)
    repo_root = Path(__file__).resolve().parents[2]
    assert directory.is_absolute()
    assert directory == repo_root / "harness-local" / "performance"

    worker = f"default-test-{uuid.uuid4().hex}"
    recorder = PerformanceRecorder(directory, worker_id=worker)
    stem = hashlib.sha256(worker.encode()).hexdigest()[:16]
    recorder.start()
    try:
        info = directory.lstat()
        assert stat.S_ISDIR(info.st_mode)
        assert info.st_uid == os.getuid()
        assert info.st_mode & 0o077 == 0, oct(info.st_mode)
        recorder.span("77", "compose", 12, "ok")
        result = _wait_for_spans(recorder.socket_path, "77", 1)
        assert result["spans"][0]["stage"] == "compose"
    finally:
        recorder.close()
        for path in directory.glob(f"{stem}*"):
            path.unlink(missing_ok=True)


def test_empty_directory_or_master_off_disables_everything() -> None:
    assert make_settings(telemetry_dir="").telemetry_on is False
    assert make_settings(telemetry=False).telemetry_on is False
    assert make_settings(telemetry=False, telemetry_dir=".cache/telemetry").telemetry is False


def test_env_overrides_and_legacy_names_are_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`TDT_TELEMETRY_DIR` is the one name; the two legacy spellings are gone, not aliased."""
    monkeypatch.setenv("TDT_TELEMETRY", "false")
    monkeypatch.setenv("TDT_TELEMETRY_KINDS", "jobs, http")
    monkeypatch.setenv("TDT_TELEMETRY_DIR", str(tmp_path / "new"))
    settings = make_settings()
    assert settings.telemetry is False
    assert settings.telemetry_kinds == "jobs,http"
    assert settings.telemetry_dir == str(tmp_path / "new")

    # The legacy TDT_ name is now an unknown TDT_ variable: Settings refuses it outright.
    monkeypatch.setenv("TDT_PERFORMANCE_DIR", str(tmp_path / "legacy"))
    with pytest.raises(ValidationError, match="unknown environment variable"):
        make_settings()
    monkeypatch.delenv("TDT_PERFORMANCE_DIR")

    # The bare name never had the TDT_ prefix, so it is ignored either way: alone the default
    # stands, and beside the real name the real name wins.
    monkeypatch.delenv("TDT_TELEMETRY_DIR")
    monkeypatch.setenv("PERFORMANCE_DIR", str(tmp_path / "bare"))
    assert make_settings().telemetry_dir == DEFAULT_TELEMETRY_DIR
    monkeypatch.setenv("TDT_TELEMETRY_DIR", str(tmp_path / "new"))
    assert make_settings().telemetry_dir == str(tmp_path / "new")


def test_unknown_telemetry_kind_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_settings(telemetry_kinds="jobs,bogus")


def test_telemetry_fields_round_trip_their_own_dump(tmp_path: Path) -> None:
    settings = make_settings(
        telemetry=False, telemetry_dir=str(tmp_path / "t"), telemetry_kinds="jobs,http"
    )
    assert Settings.model_validate(settings.model_dump()) == settings


def test_unknown_tdt_env_var_is_still_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TDT_TYPOED_SETTING_NAME", "x")
    with pytest.raises(ValidationError):
        make_settings()


def _api_database(directory: Path) -> Path:
    """The default telemetry database this process's API recorder writes (`api:<pid>`)."""
    stem = hashlib.sha256(f"api:{os.getpid()}".encode()).hexdigest()[:16]
    return directory / f"{stem}.duckdb"


def _healthz_rows(path: Path) -> int:
    """How many /healthz 200 product spans `path` already holds; 0 when it holds none yet."""
    if not path.exists():
        return 0
    conn = duckdb.connect(str(path), read_only=True)
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM product_spans WHERE route = '/healthz' AND status = 200"
        ).fetchone()
        return int(row[0]) if row else 0
    except duckdb.Error:
        return 0
    finally:
        conn.close()


def test_default_app_writes_a_product_span_to_the_default_directory() -> None:
    """The default-on app writes to the default dir: this process's own file, not a snapshot.

    The default dir is shared across xdist workers (each writes `sha256("api:<pid>")[:16].duckdb`),
    so snapshotting file names read another worker's spans and called them ours (CI run
    20261218T070814: `('/healthz', 200)` missing from `[('/{unmatched}', 200)]`). Count our own
    process file before and after instead: the file may predate this test in the same worker.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings = make_settings()
    directory = Path(settings.telemetry_dir)
    path = _api_database(directory)
    existed = path.exists()
    before = _healthz_rows(path)
    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200
    try:
        assert _healthz_rows(path) > before, (
            "default-on API wrote no /healthz product span to the default directory"
        )
    finally:
        if not existed:
            path.unlink(missing_ok=True)
            Path(str(path) + ".wal").unlink(missing_ok=True)
            path.with_suffix(".lease").unlink(missing_ok=True)


# --- Kinds selector ---------------------------------------------------------


def test_kind_mapping_is_the_single_owner() -> None:
    assert KIND_TABLES == {
        "jobs": "spans",
        "http": "product_spans",
        "resources": "resource_samples",
    }
    assert parse_kinds("") == frozenset(KIND_TABLES)
    assert parse_kinds(None) == frozenset(KIND_TABLES)
    assert parse_kinds("jobs, http") == frozenset({"jobs", "http"})
    with pytest.raises(ValueError):
        parse_kinds("jobs, bogus")


@pytest.mark.parametrize(
    ("kinds", "written", "skipped"),
    [
        ("jobs", {"spans": 1, "product_spans": 0}, "resource_samples"),
        ("http", {"spans": 0, "product_spans": 1}, "resource_samples"),
        ("resources", {"spans": 0, "product_spans": 0}, "resource_samples"),
    ],
)
def test_recorder_writes_only_the_selected_kinds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kinds: str, written: dict, skipped: str
) -> None:
    monkeypatch.setattr("app.telemetry._SAMPLE_INTERVAL_SECONDS", 0.01)
    directory = Path(tempfile.mkdtemp(prefix=f"tel-{kinds}-", dir=os.sep + "tmp"))
    os.chmod(directory, 0o700)
    recorder = PerformanceRecorder(directory, worker_id="kinds", kinds=kinds)
    recorder.start()
    try:
        recorder.span("123", "compose", 45, "ok")
        recorder.http_span(
            method="GET",
            route="/healthz",
            status=200,
            duration_ms=1.5,
            query_count=0,
            rows_returned=0,
            response_bytes=10,
        )
        import time

        time.sleep(0.15)
    finally:
        recorder.close()
    counts = _table_counts(directory)
    shutil.rmtree(directory, ignore_errors=True)
    for table, count in written.items():
        assert counts.get(table, 0) == count, (kinds, table, counts)
    if "resources" in kinds:
        assert counts.get(skipped, 0) > 0, counts
    else:
        assert counts.get(skipped, 0) == 0, counts
    assert recorder.dropped == 0


# --- Ingest path passes the hooks ------------------------------------------


async def test_scheduled_ingest_writes_real_source_and_stage_spans(tmp_path: Path) -> None:
    """The scheduled path must pass on_source/on_stage so fetch/store spans exist."""
    directory = Path(tempfile.mkdtemp(prefix="tel-ingest-", dir=os.sep + "tmp"))
    os.chmod(directory, 0o700)
    recorder = PerformanceRecorder(directory, worker_id="ingest")
    recorder.start()
    source_id = uuid.uuid4()

    async def refresh(*args, **kwargs):
        kwargs["on_stage"](source_id, "fetch", 11, "ok")
        kwargs["on_stage"](source_id, "store", 7, "ok")
        kwargs["on_source"](source_id, 20, "ok")

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr("app.worker._refresh", refresh)
    monkeypatch.setattr("app.worker.pay_owed_for_paper", AsyncMock())
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(55, "ingest", uuid.uuid4(), "schedule", None)
    try:
        await _run_ingest(
            AsyncMock(),
            AsyncMock(),
            job,
            uuid.uuid4(),
            "worker",
            datetime.now(UTC),
            None,
            None,
            timedelta(),
            None,
            1,
            telemetry=recorder,
        )
        result = _wait_for_spans(recorder.socket_path, "55", 4)
        stages = {(span["stage"], span["source_id"]) for span in result["spans"]}
        assert ("fetch", str(source_id)) in stages
        assert ("store", str(source_id)) in stages
        assert ("source", str(source_id)) in stages
        assert ("job", None) in stages
    finally:
        monkeypatch.undo()
        recorder.close()
        shutil.rmtree(directory, ignore_errors=True)


async def test_fetch_now_ingest_passes_stage_callback_to_fetch_one(monkeypatch) -> None:
    source_id = uuid.uuid4()
    recorder = MagicMock()
    seen: dict = {}

    async def fetch_one(*args, **kwargs):
        seen.update(kwargs)
        kwargs["on_stage"](source_id, "fetch", 3, "ok")
        kwargs["on_source"](source_id, 4, "ok")

    monkeypatch.setattr("app.worker._fetch_one", fetch_one)
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(56, "ingest", uuid.uuid4(), "manual", None, source_id=source_id)
    await _run_ingest(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    assert "on_stage" in seen and "on_source" in seen
    recorder.span.assert_any_call("56", "fetch", 3, "ok", source_id=str(source_id))
    recorder.span.assert_any_call("56", "source", 4, "ok", source_id=str(source_id))


# --- Master toggle at the process adapters ---------------------------------


def test_worker_cli_respects_master_toggle(monkeypatch, tmp_path: Path) -> None:
    from app import worker_cli

    monkeypatch.setenv("RUN_WORKER", "1")
    monkeypatch.setattr("app.main.setup_logging", lambda: None)
    monkeypatch.setattr(worker_cli, "worker_id", lambda: "worker")
    monkeypatch.setattr(worker_cli, "register_plugins", lambda *args: ({}, []))
    monkeypatch.setattr(worker_cli, "catalog_blocking", lambda *args: None)
    monkeypatch.setattr(worker_cli, "beat_once_blocking", lambda *args: None)
    monkeypatch.setattr(worker_cli.signal, "signal", lambda *args: None)
    monkeypatch.setattr(worker_cli, "async_sessionmaker", lambda *args, **kwargs: MagicMock())
    monkeypatch.setattr(worker_cli, "load_provider_apps", AsyncMock(return_value={}))
    monkeypatch.setattr(
        worker_cli.db,
        "create_async_engine_from_settings",
        lambda *args: SimpleNamespace(dispose=AsyncMock()),
    )
    settings = SimpleNamespace(
        plugins_dir=None,
        telemetry=False,
        telemetry_dir=str(tmp_path),
        telemetry_kinds="",
        ingest_lead_time_minutes=5,
        secrets_key=SimpleNamespace(get_secret_value=lambda: "test"),
    )
    monkeypatch.setattr(worker_cli, "load_settings", lambda: settings)
    factory = MagicMock()
    monkeypatch.setattr("app.telemetry.PerformanceRecorder", factory)
    tick = MagicMock(side_effect=KeyboardInterrupt)
    monkeypatch.setattr(worker_cli, "work_tick_blocking", tick)
    with pytest.raises(KeyboardInterrupt):
        worker_cli.main()
    factory.assert_not_called()
    assert tick.call_args.kwargs["telemetry"] is None


def test_http_middleware_respects_master_toggle_and_kinds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    off = tmp_path / "off"
    with TestClient(create_app(make_settings(telemetry=False, telemetry_dir=str(off)))) as client:
        assert client.get("/healthz").status_code == 200
    assert not off.exists()

    with TestClient(create_app(make_settings(telemetry_dir=""))) as client:
        assert client.get("/healthz").status_code == 200

    jobs_only = Path(tempfile.mkdtemp(prefix="tel-http-", dir=os.sep + "tmp"))
    os.chmod(jobs_only, 0o700)
    with TestClient(
        create_app(make_settings(telemetry_dir=str(jobs_only), telemetry_kinds="jobs"))
    ) as client:
        assert client.get("/healthz").status_code == 200
    counts = _table_counts(jobs_only)
    shutil.rmtree(jobs_only, ignore_errors=True)
    assert counts.get("product_spans", 0) == 0


# --- One owner for "is telemetry on" ---------------------------------------


@pytest.mark.parametrize(
    ("telemetry", "has_directory"),
    [(True, True), (True, False), (False, True), (False, False)],
)
def test_worker_and_api_adapters_agree_with_settings_telemetry_on(
    telemetry: bool, has_directory: bool
) -> None:
    """Both process adapters enable iff `Settings.telemetry_on`, on/off x empty/non-empty."""
    from fastapi import FastAPI
    from sqlalchemy import create_engine

    from app.http_telemetry import enable_if_configured
    from app.telemetry_boot import start_worker_recorder

    # A short path: the recorder's Unix socket path has a ~100-byte limit.
    base = Path(tempfile.mkdtemp(prefix="tel-", dir=os.sep + "tmp")) if has_directory else None
    directory = str(base / "perf") if base is not None else ""
    settings = make_settings(telemetry=telemetry, telemetry_dir=directory)
    worker = start_worker_recorder(settings, worker_id="test")
    engine = create_engine("sqlite://")
    try:
        api = enable_if_configured(FastAPI(), SimpleNamespace(sync_engine=engine), settings)
    finally:
        engine.dispose()
    try:
        assert (worker is not None) == settings.telemetry_on
        assert (api is not None) == settings.telemetry_on
        assert (worker is not None) == (api is not None)
    finally:
        if worker is not None:
            worker.close()
        if api is not None:
            api.close()
        if base is not None:
            shutil.rmtree(base, ignore_errors=True)


def test_both_adapters_ask_the_one_shared_predicate(monkeypatch, tmp_path: Path) -> None:
    """One owner: adapters never re-derive the answer from telemetry/telemetry_dir."""
    from fastapi import FastAPI
    from sqlalchemy import create_engine

    import app.config_telemetry as config_telemetry
    from app.http_telemetry import enable_if_configured
    from app.telemetry_boot import start_worker_recorder

    directory = tmp_path / "perf"
    settings = SimpleNamespace(telemetry=True, telemetry_dir=str(directory), telemetry_kinds="")
    monkeypatch.setattr(config_telemetry, "telemetry_on", lambda _settings: False)
    assert start_worker_recorder(settings, worker_id="test") is None
    engine = create_engine("sqlite://")
    try:
        assert (
            enable_if_configured(FastAPI(), SimpleNamespace(sync_engine=engine), settings) is None
        )
    finally:
        engine.dispose()
    assert not directory.exists()
