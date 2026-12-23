"""Real disposable PostgreSQL backup, verify, restore and reset-preflight drills."""

from __future__ import annotations

import shutil
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.core.source_secrets import encrypt_secrets
from app.db import to_sync_url
from app.db_targets import ResetRefused, parse_database_url, preflight_reset_target
from tests.db_server import scratch_database

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.db_backup import (  # noqa: E402
    WrongSecretsKey,
    backup_database,
    code_state,
    main,
    read_restored_database,
    restore_drill,
    verify_backup,
)

KEY = "k" * MIN_SECRETS_KEY_BYTES
OTHER_KEY = "z" * MIN_SECRETS_KEY_BYTES
ITEM_SENTINEL = "PRIVATE-ITEM-CONTENT-SENTINEL"


def _require_tools() -> None:
    if not (shutil.which("pg_dump") and shutil.which("pg_restore")):
        pytest.skip("pg_dump/pg_restore not installed")


def _dsn(url: URL) -> str:
    return url.render_as_string(hide_password=False)


def _settings(url: str, tmp_path: Path, **overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": url,
        "secrets_key": KEY,
        "environment": "development",
        "db_backup_dir": tmp_path / "backups",
        "db_backup_verify_after_dump": True,
    }
    return Settings(**{**base, **overrides})


def _seed_source(url: URL) -> None:
    engine = create_engine(to_sync_url(_dsn(url)))
    try:
        with engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE backup_probe (id integer PRIMARY KEY, body text NOT NULL)")
            )
            connection.execute(
                text("INSERT INTO backup_probe (id, body) VALUES (1, :body)"),
                {"body": ITEM_SENTINEL},
            )
            connection.execute(
                text("CREATE TABLE sources (id integer PRIMARY KEY, secrets_encrypted bytea)")
            )
            token = encrypt_secrets({"api_token": "stored-secret-value"}, key=KEY)
            connection.execute(
                text("INSERT INTO sources (id, secrets_encrypted) VALUES (1, :token)"),
                {"token": token},
            )
    finally:
        engine.dispose()


@pytest.mark.slow
def test_real_pg_backup_verify_restore_drill_and_wrong_key_refusal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _require_tools()
    suffix = uuid.uuid4().hex[:12]
    with scratch_database(f"tdt_backup_src_{suffix}") as source_url:
        _seed_source(source_url)
        settings = _settings(_dsn(source_url), tmp_path)
        result = backup_database(settings)
        assert result.dump_path.is_file()
        assert result.manifest_path.is_file()
        assert result.manifest.table_count == 2
        assert result.manifest.code_sha == code_state().sha
        assert result.manifest.database.database == source_url.database
        verify_backup(result.manifest_path, settings)
        assert main(["verify", "--manifest", str(result.manifest_path)], settings=settings) == 0
        out, err = capsys.readouterr()
        for forbidden in (KEY, _dsn(source_url), ITEM_SENTINEL):
            assert forbidden not in out and forbidden not in err
        assert f":{source_url.password}@" not in out and f":{source_url.password}@" not in err
        with scratch_database(f"tdt_restore_{suffix}") as restore_url:
            restored = restore_drill(result.manifest_path, settings, scratch_url=_dsn(restore_url))
            assert restored.destination.database == f"tdt_restore_{suffix}"
            assert restored.readback.table_count == 2
            assert restored.readback.secrets_checked == 1
            restored_engine = create_engine(to_sync_url(_dsn(restore_url)))
            try:
                with restored_engine.connect() as connection:
                    body = connection.execute(
                        text("SELECT body FROM backup_probe WHERE id = 1")
                    ).scalar_one()
                assert body == ITEM_SENTINEL
            finally:
                restored_engine.dispose()
            wrong = _settings(_dsn(source_url), tmp_path, secrets_key=OTHER_KEY)
            with pytest.raises(WrongSecretsKey):
                restore_drill(result.manifest_path, wrong, scratch_url=_dsn(restore_url))
            with pytest.raises(WrongSecretsKey):
                read_restored_database(_dsn(restore_url), result.manifest, wrong)


@pytest.mark.slow
def test_real_pg_reset_preflight_refuses_empty_and_shared_targets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    suffix = uuid.uuid4().hex[:12]
    with scratch_database(f"tdt_backup_empty_{suffix}") as empty_url:
        identity = parse_database_url(_dsn(empty_url))
        engine = create_engine(to_sync_url(_dsn(empty_url)))
        try:
            with engine.connect() as connection, pytest.raises(ResetRefused):
                preflight_reset_target(connection, identity)
        finally:
            engine.dispose()
    with scratch_database(f"tdt_backup_dev_{suffix}") as url:
        identity = parse_database_url(_dsn(url))
        engine = create_engine(to_sync_url(_dsn(url)))
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE probe (id integer PRIMARY KEY)"))
            with engine.connect() as connection:
                preflight = preflight_reset_target(connection, identity)
                assert preflight.table_count >= 1
                with (
                    engine.connect() as second,
                    engine.connect() as checker,
                    pytest.raises(ResetRefused),
                ):
                    second.execute(text("SELECT 1"))
                    preflight_reset_target(checker, identity)
        finally:
            engine.dispose()
        settings = _settings(_dsn(url), tmp_path)
        assert (
            main(
                ["check-reset", "--confirm-database", str(identity.database)],
                settings=settings,
            )
            == 0
        )
        out, err = capsys.readouterr()
        assert f"reset check: {identity.label()}" in out
        assert "tables>=1" not in out and "tables=" in out
        assert main(["check-reset", "--confirm-database", "wrong"], settings=settings) == 2
        out, err = capsys.readouterr()
        assert "refused" in err and KEY not in out and KEY not in err
