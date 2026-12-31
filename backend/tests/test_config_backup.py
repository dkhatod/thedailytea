"""Typed local PostgreSQL backup settings (Stage 2 B5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.config import MIN_SECRETS_KEY_BYTES, Settings, load_settings

KEY = "k" * MIN_SECRETS_KEY_BYTES
URL = "postgresql://u:p@localhost:5432/dailytea"


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {"database_url": URL, "secrets_key": KEY}
    return Settings(**{**base, **overrides})


def test_backup_settings_have_safe_local_defaults() -> None:
    settings = make_settings()
    assert settings.db_backup_enabled is True
    assert settings.db_backup_dir == Path("data/backups")
    assert settings.db_backup_retention_days == 30
    assert settings.db_erasure_tombstone_file == Path("data/erasure-tombstones.jsonl")
    assert settings.db_backup_pg_dump == "pg_dump"
    assert settings.db_backup_pg_restore == "pg_restore"
    assert settings.db_backup_verify_after_dump is True


def test_backup_settings_accept_non_default_values(tmp_path: Path) -> None:
    settings = make_settings(
        db_backup_enabled=False,
        db_backup_dir=tmp_path / "saves",
        db_backup_retention_days=45,
        db_erasure_tombstone_file=tmp_path / "erasure" / "tombstones.jsonl",
        db_backup_pg_dump="/opt/pg/bin/pg_dump",
        db_backup_pg_restore="/opt/pg/bin/pg_restore",
        db_backup_verify_after_dump=False,
    )
    assert settings.db_backup_enabled is False
    assert settings.db_backup_dir == tmp_path / "saves"
    assert settings.db_backup_retention_days == 45
    assert settings.db_erasure_tombstone_file == tmp_path / "erasure" / "tombstones.jsonl"
    assert settings.db_backup_pg_dump == "/opt/pg/bin/pg_dump"
    assert settings.db_backup_pg_restore == "/opt/pg/bin/pg_restore"
    assert settings.db_backup_verify_after_dump is False


def test_backup_settings_load_from_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("SECRETS_KEY", KEY)
    monkeypatch.setenv("DB_BACKUP_DIR", str(tmp_path / "env-saves"))
    monkeypatch.setenv("DB_BACKUP_RETENTION_DAYS", "21")
    monkeypatch.setenv("DB_ERASURE_TOMBSTONE_FILE", str(tmp_path / "env-tombstones.jsonl"))
    monkeypatch.setenv("DB_BACKUP_ENABLED", "false")
    settings = load_settings()
    assert settings.db_backup_dir == tmp_path / "env-saves"
    assert settings.db_backup_retention_days == 21
    assert settings.db_erasure_tombstone_file == tmp_path / "env-tombstones.jsonl"
    assert settings.db_backup_enabled is False


def test_backup_env_names_are_declared_on_settings_and_typos_are_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("SECRETS_KEY", KEY)
    assert "TDT_DB_BACKUP_DIR" in Settings.tdt_env_names()
    assert "TDT_DB_ERASURE_TOMBSTONE_FILE" in Settings.tdt_env_names()
    monkeypatch.setenv("TDT_DB_BACKUP_DIRR", str(tmp_path / "typo"))
    with pytest.raises(ValidationError):
        load_settings()


@pytest.mark.parametrize(
    "overrides",
    [
        {"db_backup_dir": "https://example.com/backups"},
        {"db_backup_dir": ""},
        {"db_erasure_tombstone_file": "https://example.com/tombstones.jsonl"},
        {"db_erasure_tombstone_file": ""},
        {"db_backup_retention_days": 0},
        {"db_backup_retention_days": 3651},
        {"db_backup_pg_dump": "   "},
        {"db_backup_pg_restore": ""},
    ],
)
def test_invalid_backup_settings_are_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_settings(**overrides)
