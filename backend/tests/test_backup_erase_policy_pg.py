"""Real disposable PostgreSQL erase-tombstone restore drill and backup rotation tests."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.db import to_sync_url
from app.services import reader_plan
from app.services.artifact_manifest import build_artifact_manifest
from app.services.erasure_log import record_tombstone
from tests.db_server import scratch_database

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.db_backup import (  # noqa: E402
    ResidualErasedData,
    RestoreFailed,
    backup_database,
    read_restored_database,
    restore_drill,
    verify_backup,
)

KEY = "k" * MIN_SECRETS_KEY_BYTES
FONT_NAME = "newsreader-400-opsz16.woff2"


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


def _edition_manifest(edition_id: uuid.UUID, paper_id: uuid.UUID) -> dict[str, Any]:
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
                        "lines": ["Erase drill line"],
                    }
                ],
            }
        ],
        "reading_order": [],
    }
    built = reader_plan.wire_artifacts(plan)
    font_path = ROOT / "frontend" / "static" / "fonts" / "curated" / FONT_NAME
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
                "file": FONT_NAME,
                "typeface": "Newsreader",
                "licence": "OFL-1.1",
                "sha256": hashlib.sha256(font_path.read_bytes()).hexdigest(),
            }
        ],
    )
    return {"manifest": manifest, "plan": plan, "built": built}


def _seed_two_editions(url: URL) -> dict[str, uuid.UUID]:
    alice = uuid.uuid4()
    bob = uuid.uuid4()
    alice_edition = uuid.uuid4()
    bob_edition = uuid.uuid4()
    alice_paper = uuid.uuid4()
    bob_paper = uuid.uuid4()
    engine = create_engine(to_sync_url(_dsn(url)))
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE users (id uuid PRIMARY KEY)"))
            connection.execute(
                text("CREATE TABLE papers (id uuid PRIMARY KEY, user_id uuid NOT NULL)")
            )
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
            connection.execute(text("INSERT INTO users (id) VALUES (:id)"), {"id": alice})
            connection.execute(text("INSERT INTO users (id) VALUES (:id)"), {"id": bob})
            for owner, paper_id, edition_id, number in (
                (alice, alice_paper, alice_edition, 1),
                (bob, bob_paper, bob_edition, 2),
            ):
                payload = _edition_manifest(edition_id, paper_id)
                connection.execute(
                    text("INSERT INTO papers (id, user_id) VALUES (:id, :owner)"),
                    {"id": paper_id, "owner": owner},
                )
                connection.execute(
                    text(
                        "INSERT INTO editions"
                        " (id, user_id, paper_id, number, composed_at, artifact_manifest)"
                        " VALUES (:id, :owner, :paper, :number, now(), CAST(:manifest AS jsonb))"
                    ),
                    {
                        "id": edition_id,
                        "owner": owner,
                        "paper": paper_id,
                        "number": number,
                        "manifest": json.dumps(payload["manifest"]),
                    },
                )
                connection.execute(
                    text(
                        "INSERT INTO edition_page_plans"
                        " (edition_id, user_id, frame_id, page_plan)"
                        " VALUES (:id, :owner, 'a4', CAST(:plan AS jsonb))"
                    ),
                    {
                        "id": edition_id,
                        "owner": owner,
                        "plan": json.dumps(payload["plan"]),
                    },
                )
                for page_n, wire in payload["built"].items():
                    connection.execute(
                        text(
                            "INSERT INTO edition_plan_wire"
                            " (edition_id, user_id, frame_id, page_n, gzip, etag)"
                            " VALUES (:id, :owner, 'a4', :pn, :gzip, :etag)"
                        ),
                        {
                            "id": edition_id,
                            "owner": owner,
                            "pn": page_n,
                            "gzip": wire.gzip,
                            "etag": wire.etag,
                        },
                    )
    finally:
        engine.dispose()
    return {
        "alice": alice,
        "bob": bob,
        "alice_edition": alice_edition,
        "bob_edition": bob_edition,
    }


def _delete_live_user(url: str, user_id: uuid.UUID) -> None:
    engine = create_engine(to_sync_url(url))
    try:
        with engine.begin() as connection:
            for statement in (
                "DELETE FROM edition_plan_wire WHERE user_id = :uid",
                "DELETE FROM edition_page_plans WHERE user_id = :uid",
                "DELETE FROM editions WHERE user_id = :uid",
                "DELETE FROM papers WHERE user_id = :uid",
                "DELETE FROM users WHERE id = :uid",
            ):
                connection.execute(text(statement), {"uid": user_id})
    finally:
        engine.dispose()


def _counts_for(url: str, user_id: uuid.UUID) -> dict[str, int]:
    engine = create_engine(to_sync_url(url))
    try:
        with engine.connect() as connection:
            queries = {
                "users": ("SELECT count(*) FROM users WHERE id = :uid", "uid"),
                "papers": ("SELECT count(*) FROM papers WHERE user_id = :uid", "uid"),
                "editions": ("SELECT count(*) FROM editions WHERE user_id = :uid", "uid"),
                "plans": (
                    "SELECT count(*) FROM edition_page_plans WHERE user_id = :uid",
                    "uid",
                ),
                "wires": (
                    "SELECT count(*) FROM edition_plan_wire WHERE user_id = :uid",
                    "uid",
                ),
            }
            return {
                name: int(connection.execute(text(sql), {param: user_id}).scalar_one())
                for name, (sql, param) in queries.items()
            }
    finally:
        engine.dispose()


@pytest.mark.slow
def test_real_pg_erase_tombstone_reconciles_restore_and_new_backup_excludes_erased(
    tmp_path: Path,
) -> None:
    _require_tools()
    suffix = uuid.uuid4().hex[:12]
    with scratch_database(f"tdt_backup_src_{suffix}") as source_url:
        seed = _seed_two_editions(source_url)
        alice, bob = seed["alice"], seed["bob"]
        bob_edition = seed["bob_edition"]
        settings = _settings(_dsn(source_url), tmp_path)
        old = backup_database(settings)
        verify_backup(old.manifest_path, settings)
        record_tombstone(
            settings.db_erasure_tombstone_file,
            user_id=alice,
            backup_dir=settings.db_backup_dir,
            now=datetime.now(UTC),
        )
        before = sorted(path.name for path in settings.db_backup_dir.iterdir())
        with pytest.raises(ResidualErasedData):
            backup_database(settings)
        assert sorted(path.name for path in settings.db_backup_dir.iterdir()) == before

        _delete_live_user(_dsn(source_url), alice)
        assert all(value == 0 for value in _counts_for(_dsn(source_url), alice).values())
        after_settings = _settings(
            _dsn(source_url), tmp_path, db_backup_dir=tmp_path / "backups-after"
        )
        new = backup_database(after_settings)
        verify_backup(new.manifest_path, after_settings)

        no_tombstone = _settings(
            _dsn(source_url),
            tmp_path,
            db_erasure_tombstone_file=tmp_path / "none.jsonl",
        )
        with scratch_database(f"tdt_restore_plain_{suffix}") as scratch_url:
            plain = restore_drill(old.manifest_path, no_tombstone, scratch_url=_dsn(scratch_url))
            assert plain.tombstones_applied == 0
            assert _counts_for(_dsn(scratch_url), alice)["users"] == 1
            with pytest.raises(RestoreFailed):
                read_restored_database(_dsn(scratch_url), old.manifest, settings)

        with scratch_database(f"tdt_restore_old_{suffix}") as scratch_url:
            restored = restore_drill(old.manifest_path, settings, scratch_url=_dsn(scratch_url))
            assert restored.tombstones_applied == 1
            assert restored.erased_rows >= 5
            assert restored.readback.edition is not None
            assert restored.readback.edition.edition_id == str(bob_edition)
            assert all(value == 0 for value in _counts_for(_dsn(scratch_url), alice).values())
            bob_counts = _counts_for(_dsn(scratch_url), bob)
            assert bob_counts["users"] == 1
            assert bob_counts["papers"] == 1
            assert bob_counts["editions"] == 1
            assert bob_counts["plans"] == 1
            assert bob_counts["wires"] >= 1

        with scratch_database(f"tdt_restore_new_{suffix}") as scratch_url:
            restored_new = restore_drill(
                new.manifest_path, after_settings, scratch_url=_dsn(scratch_url)
            )
            assert restored_new.tombstones_applied == 1
            assert restored_new.readback.edition is not None
            assert restored_new.readback.edition.edition_id == str(bob_edition)
            assert all(value == 0 for value in _counts_for(_dsn(scratch_url), alice).values())
            assert _counts_for(_dsn(scratch_url), bob)["editions"] == 1
