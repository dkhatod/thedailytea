"""Backup expiry, rotation and external erasure tombstone policy tests."""

from __future__ import annotations

import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.services.account_erase import erase_disclosure
from app.services.erasure_log import (
    ErasureRefused,
    TombstoneLogInvalid,
    read_tombstones,
    record_tombstone,
    tombstoned_user_ids,
    validate_tombstone_path,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.backup.lifecycle import prune_expired_backups  # noqa: E402
from scripts.db_backup import (  # noqa: E402
    ExpiredBackup,
    RestoreReadback,
    ToolResult,
    backup_database,
    restore_drill,
    verify_backup,
)

KEY = "k" * MIN_SECRETS_KEY_BYTES
PASSWORD = "s3cret-pw"
CODE_SHA = "a" * 40
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
DEV_URL = f"postgresql://dailytea:{PASSWORD}@localhost:5432/dailytea"


def make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": DEV_URL,
        "secrets_key": KEY,
        "environment": "development",
        "allowed_origins": "https://tea.example.com",
        "test_database_url": None,
        "db_backup_dir": tmp_path / "backups",
        "db_erasure_tombstone_file": tmp_path / "erasure-tombstones.jsonl",
        "db_backup_verify_after_dump": False,
    }
    return Settings(**{**base, **overrides})


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[list[str], dict[str, str]]] = []

    def __call__(self, argv: list[str], env: dict[str, str]) -> ToolResult:
        self.calls.append((list(argv), dict(env)))
        if argv[0].endswith("pg_dump"):
            target = Path(argv[argv.index("--file") + 1])
            target.write_bytes(b"PGDMP-fake-dump")
            return ToolResult(0, "", "")
        if argv[0].endswith("pg_restore"):
            return ToolResult(0, "", "")
        raise AssertionError(f"unexpected tool {argv[0]}")


def fake_readback(table_count: int):
    def read(scratch_url: str, manifest: Any, settings: Settings) -> RestoreReadback:
        return RestoreReadback(table_count=table_count, secrets_checked=0)

    return read


def run_backup(settings: Settings, runner: FakeRunner, **kwargs: Any):
    options: dict[str, Any] = {
        "code_sha": CODE_SHA,
        "code_dirty": False,
        "now": NOW,
        "table_count": 7,
        "runner": runner,
    }
    options.update(kwargs)
    return backup_database(settings, **options)


def test_expired_backup_is_refused_by_verify_and_restore_before_pg_restore(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path)
    runner = FakeRunner()
    result = run_backup(settings, runner)
    verify_backup(
        result.manifest_path,
        settings,
        expected_code_sha=CODE_SHA,
        runner=runner,
        now=NOW + timedelta(days=29),
    )
    expired = NOW + timedelta(days=31)
    with pytest.raises(ExpiredBackup):
        verify_backup(
            result.manifest_path,
            settings,
            expected_code_sha=CODE_SHA,
            runner=runner,
            now=expired,
        )
    runner.calls.clear()
    scratch = "postgresql://dailytea:pw@localhost:5432/tdt_restore_expired"
    with pytest.raises(ExpiredBackup):
        restore_drill(
            result.manifest_path,
            settings,
            scratch_url=scratch,
            expected_code_sha=CODE_SHA,
            runner=runner,
            readback=fake_readback(7),
            now=expired,
        )
    assert runner.calls == []


def test_prune_and_auto_rotation_remove_only_expired_bundles(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    runner = FakeRunner()
    first = run_backup(settings, runner)
    assert first.pruned == ()
    assert prune_expired_backups(settings.db_backup_dir, now=NOW + timedelta(days=29)) == ()
    assert first.manifest_path.is_file()
    second = run_backup(settings, runner, now=NOW + timedelta(days=31))
    first_stem = first.manifest_path.name.removesuffix(".manifest.json")
    second_stem = second.manifest_path.name.removesuffix(".manifest.json")
    assert second.pruned == (first_stem,)
    assert not first.manifest_path.exists()
    assert not first.dump_path.exists()
    assert first.manifest.asset_dir is not None
    assert not (settings.db_backup_dir / first.manifest.asset_dir).exists()
    assert second.manifest_path.is_file()
    assert second.dump_path.is_file()
    remaining = prune_expired_backups(settings.db_backup_dir, now=NOW + timedelta(days=62))
    assert remaining == (second_stem,)
    assert not second.manifest_path.exists()


def test_tombstone_log_is_durable_idempotent_private_and_outside_backups(
    tmp_path: Path,
) -> None:
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    log = tmp_path / "erasure" / "tombstones.jsonl"
    alice = uuid.uuid4()
    bob = uuid.uuid4()
    first = record_tombstone(log, user_id=alice, backup_dir=backup_dir, now=NOW)
    again = record_tombstone(log, user_id=alice, backup_dir=backup_dir, now=NOW)
    assert first == again
    second = record_tombstone(
        log, user_id=bob, backup_dir=backup_dir, now=NOW + timedelta(minutes=1)
    )
    assert first.user_id == str(alice)
    assert second.user_id == str(bob)
    assert read_tombstones(log) == (first, second)
    assert tombstoned_user_ids(log) == (str(alice), str(bob))
    assert log.read_text().count("\n") == 2
    assert log.stat().st_mode & 0o777 == 0o600
    assert log.parent.stat().st_mode & 0o777 == 0o700
    with pytest.raises(ErasureRefused):
        record_tombstone(backup_dir / "tombstones.jsonl", user_id=alice, backup_dir=backup_dir)
    with pytest.raises(ErasureRefused):
        validate_tombstone_path(backup_dir / "nested" / "t.jsonl", backup_dir=backup_dir)
    with pytest.raises(ErasureRefused):
        validate_tombstone_path(Path("https://example.com/t.jsonl"), backup_dir=backup_dir)
    with pytest.raises(TombstoneLogInvalid):
        log.write_text(log.read_text() + "{not-json}\n")
        read_tombstones(log)


def test_backup_refuses_tombstone_path_inside_backup_directory_before_pg_dump(
    tmp_path: Path,
) -> None:
    settings = make_settings(
        tmp_path, db_erasure_tombstone_file=tmp_path / "backups" / "tombstones.jsonl"
    )
    runner = FakeRunner()
    with pytest.raises(ErasureRefused):
        run_backup(settings, runner)
    assert runner.calls == []


def test_erase_disclosure_states_30_day_expiry_tombstones_and_restore_reapply() -> None:
    disclosure = erase_disclosure()
    assert disclosure["backup_retention_days"] == 30
    assert disclosure["erasure_tombstones_outside_backups"] is True
    assert disclosure["restore_reapplies_erasures"] is True
    text = disclosure["backup_expiry"].lower()
    assert "30" in text and "tombstone" in text and "restore" in text
    assert erase_disclosure(retention_days=45)["backup_retention_days"] == 45
