"""A configured worker owns and closes its recorder."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app import worker_cli
from app.config import load_settings
from app.config_telemetry import DEFAULT_TELEMETRY_DIR


@pytest.mark.parametrize("value", [None, "", "/var/lib/dailytea/performance"])
def test_real_settings_accepts_telemetry_directory(monkeypatch, value):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setenv("SECRETS_KEY", "x" * 32)
    monkeypatch.delenv("PERFORMANCE_DIR", raising=False)
    if value is not None:
        monkeypatch.setenv("TDT_TELEMETRY_DIR", value)
    expected = DEFAULT_TELEMETRY_DIR if value is None else value
    assert load_settings().telemetry_dir == expected


def test_worker_starts_and_closes_recorder(monkeypatch, tmp_path):
    monkeypatch.setenv("RUN_WORKER", "1")
    monkeypatch.setenv("TDT_TELEMETRY_DIR", str(tmp_path))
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
        telemetry_on=True,
        telemetry_dir=str(tmp_path),
        ingest_lead_time_minutes=5,
        secrets_key=SimpleNamespace(get_secret_value=lambda: "test"),
    )
    monkeypatch.setattr(worker_cli, "load_settings", lambda: settings)
    recorder = MagicMock()
    factory = MagicMock(return_value=recorder)
    monkeypatch.setattr("app.telemetry.PerformanceRecorder", factory)
    tick = MagicMock(side_effect=KeyboardInterrupt)
    monkeypatch.setattr(worker_cli, "work_tick_blocking", tick)
    with pytest.raises(KeyboardInterrupt):
        worker_cli.main()
    recorder.start.assert_called_once()
    assert tick.call_args.kwargs["telemetry"] is recorder
    recorder.close.assert_called_once()
