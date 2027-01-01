"""Real disposable PostgreSQL backup, verify, restore and reset-preflight drills."""

from __future__ import annotations

import hashlib
import json
import shutil
import socket
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.core.source_secrets import encrypt_secrets
from app.db import to_sync_url
from app.db_targets import ResetRefused, parse_database_url, preflight_reset_target
from app.services import reader_plan
from app.services.artifact_manifest import build_artifact_manifest
from tests.db_server import scratch_database

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.db_backup import (  # noqa: E402
    AssetChecksumMismatch,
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
        "db_erasure_tombstone_file": tmp_path / "erasure-tombstones.jsonl",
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


def _seed_owned_edition(url: URL) -> str:
    edition_id = uuid.uuid4()
    plan: dict[str, Any] = {
        "schema_version": "15",
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "pages": [
            {
                "n": 1,
                "role": "lead",
                "primitives": [
                    {
                        "type": "text",
                        "x_px": 12,
                        "y_px": 24,
                        "w_px": 80,
                        "h_px": 16,
                        "lines": ["Restored keepsake line"],
                    }
                ],
            }
        ],
        "reading_order": [],
    }
    built = reader_plan.wire_artifacts(plan)
    font_name = "newsreader-400-opsz16.woff2"
    font_path = ROOT / "frontend" / "static" / "fonts" / "curated" / font_name
    paper_id = uuid.uuid4()
    manifest = build_artifact_manifest(
        edition={
            "id": str(edition_id),
            "paper_id": str(paper_id),
            "number": 1,
            "local_date": "2026-12-22",
            "composed_at": "2026-12-22T12:00:00Z",
            "trigger": "manual",
            "scheduled_slot": None,
        },
        style_snapshot={},
        source_snapshot={},
        composition_version="curated/13",
        plan_schema_version=15,
        renderer_version="page-plan/15",
        page_plans={"a4": plan},
        wire_artifacts=[
            {"frame_id": "a4", "page_n": page_n, "gzip": wire.gzip, "etag": wire.etag}
            for page_n, wire in sorted(built.items())
        ],
        fonts=[
            {
                "cut": "body",
                "file": font_name,
                "typeface": "Newsreader",
                "licence": "OFL-1.1",
                "sha256": hashlib.sha256(font_path.read_bytes()).hexdigest(),
            }
        ],
    )
    owner_id = uuid.uuid4()
    engine = create_engine(to_sync_url(_dsn(url)))
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE editions ("
                    " id uuid PRIMARY KEY, user_id uuid NOT NULL, paper_id uuid NOT NULL,"
                    " number integer NOT NULL, composed_at timestamptz NOT NULL,"
                    " artifact_manifest jsonb NOT NULL)"
                )
            )
            connection.execute(
                text(
                    "CREATE TABLE edition_page_plans ("
                    " edition_id uuid NOT NULL, user_id uuid NOT NULL, frame_id text NOT NULL,"
                    " page_plan jsonb NOT NULL, PRIMARY KEY (edition_id, frame_id))"
                )
            )
            connection.execute(
                text(
                    "CREATE TABLE edition_plan_wire ("
                    " edition_id uuid NOT NULL, user_id uuid NOT NULL, frame_id text NOT NULL,"
                    " page_n smallint NOT NULL, gzip bytea NOT NULL, etag text NOT NULL,"
                    " PRIMARY KEY (edition_id, frame_id, page_n))"
                )
            )
            connection.execute(
                text(
                    "CREATE FUNCTION guard_append_only() RETURNS trigger LANGUAGE plpgsql"
                    " AS $$ BEGIN RAISE EXCEPTION 'append-only'; END; $$"
                )
            )
            connection.execute(
                text(
                    "CREATE TRIGGER edition_page_plans_append_guard BEFORE UPDATE ON"
                    " edition_page_plans FOR EACH ROW EXECUTE FUNCTION guard_append_only()"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO editions"
                    " (id, user_id, paper_id, number, composed_at, artifact_manifest)"
                    " VALUES (:id, :owner, :paper, 1, now(), CAST(:manifest AS jsonb))"
                ),
                {
                    "id": edition_id,
                    "owner": owner_id,
                    "paper": paper_id,
                    "manifest": json.dumps(manifest),
                },
            )
            connection.execute(
                text(
                    "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
                    " VALUES (:e, :u, 'a4', CAST(:plan AS jsonb))"
                ),
                {
                    "e": edition_id,
                    "u": owner_id,
                    "plan": json.dumps(plan),
                },
            )
            for page_n, wire in built.items():
                connection.execute(
                    text(
                        "INSERT INTO edition_plan_wire"
                        " (edition_id, user_id, frame_id, page_n, gzip, etag)"
                        " VALUES (:e, :u, 'a4', :pn, :gzip, :etag)"
                    ),
                    {
                        "e": edition_id,
                        "u": owner_id,
                        "pn": page_n,
                        "gzip": wire.gzip,
                        "etag": wire.etag,
                    },
                )
    finally:
        engine.dispose()
    return str(edition_id)


@pytest.mark.slow
def test_real_pg_restore_reopens_owned_edition_offline_after_tamper_refusal(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _require_tools()
    suffix = uuid.uuid4().hex[:12]
    with scratch_database(f"tdt_backup_src_{suffix}") as source_url:
        _seed_owned_edition(source_url)
        settings = _settings(_dsn(source_url), tmp_path)
        result = backup_database(settings)
        assert result.manifest.assets
        assert result.manifest.asset_dir is not None
        assert any(asset.path.endswith("curated-fonts.css") for asset in result.manifest.assets)
        assert all(".env" not in asset.path for asset in result.manifest.assets)
        raw_manifest = result.manifest_path.read_text()
        for forbidden in (KEY, _dsn(source_url), ITEM_SENTINEL):
            assert forbidden not in raw_manifest
        verify_backup(result.manifest_path, settings)

        asset = result.manifest.assets[0]
        asset_path = result.manifest_path.parent / result.manifest.asset_dir / asset.path
        original = asset_path.read_bytes()

        real_connect = socket.socket.connect

        def guarded_connect(self: socket.socket, address: Any) -> Any:
            if isinstance(address, tuple):
                host = address[0]
                if host not in ("localhost", "127.0.0.1", "::1"):
                    raise AssertionError(f"unexpected network connect to {address}")
            return real_connect(self, address)

        monkeypatch.setattr(socket.socket, "connect", guarded_connect)

        with scratch_database(f"tdt_restore_{suffix}") as restore_url:
            asset_path.write_bytes(b"tampered")
            with pytest.raises(AssetChecksumMismatch):
                restore_drill(result.manifest_path, settings, scratch_url=_dsn(restore_url))
            asset_path.write_bytes(original)

            wrong = _settings(_dsn(source_url), tmp_path, secrets_key=OTHER_KEY)
            with pytest.raises(WrongSecretsKey):
                restore_drill(result.manifest_path, wrong, scratch_url=_dsn(restore_url))

            asset_target = tmp_path / "restored-assets"
            restored = restore_drill(
                result.manifest_path,
                settings,
                scratch_url=_dsn(restore_url),
                asset_target=asset_target,
            )
            edition = restored.readback.edition
            assert edition is not None
            assert edition.frames == 1
            assert edition.pages == 1
            assert edition.primitives == 1
            assert edition.fonts_checked == 1
            assert edition.wire_bytes > 0 and edition.projection_bytes > 0
            assert restored.assets_verified == len(result.manifest.assets)
            assert restored.elapsed_seconds >= 0
            assert (asset_target / "frontend/src/lib/curated/curated-fonts.css").is_file()
            assert not (asset_target / ".env").exists()

            restored_engine = create_engine(to_sync_url(_dsn(restore_url)))
            try:
                with restored_engine.connect() as connection, pytest.raises(SQLAlchemyError):
                    connection.execute(text("UPDATE edition_page_plans SET page_plan = page_plan"))
            finally:
                restored_engine.dispose()
