from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

import pytest
from scripts import db_backup, reset_dev_db
from scripts.db_backup import (
    MANIFEST_VERSION,
    BackupManifest,
    ToolResult,
    secrets_key_fingerprint,
)

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.db_targets import ResetPreflight, parse_database_url
from tests.db_server import scratch_database

KEY = "k" * MIN_SECRETS_KEY_BYTES
OTHER_KEY = "z" * MIN_SECRETS_KEY_BYTES
PASSWORD = "s3cret-pw"
DUMP_BYTES = b"PGDMP-verified-backup"
ITEM_SENTINEL = "PRIVATE-ITEM-CONTENT-SENTINEL"
CODE_SHA = "a" * 40
OTHER_SHA = "b" * 40
URL = f"postgresql://dailytea:{PASSWORD}@localhost:5432/dailytea"


class ListRunner:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.fail = fail

    def __call__(self, argv: list[str], env: dict[str, str]) -> ToolResult:
        self.calls.append(list(argv))
        if self.fail:
            return ToolResult(1, f"{PASSWORD} {KEY} {ITEM_SENTINEL}", "")
        return ToolResult(0, "", "")


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": URL,
        "secrets_key": KEY,
        "environment": "development",
        "allowed_origins": "https://tea.example.com",
        "test_database_url": None,
    }
    if overrides.get("environment") == "production":
        base["database_direct_url"] = "postgresql://dailytea:direct-pw@localhost:5433/dailytea"
    return Settings(**{**base, **overrides})


def write_backup(
    tmp_path: Path,
    *,
    settings: Settings | None = None,
    dump_bytes: bytes = DUMP_BYTES,
    manifest: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    settings = settings or make_settings()
    dump = tmp_path / "dailytea.dump"
    dump.write_bytes(dump_bytes)
    document = BackupManifest(
        version=MANIFEST_VERSION,
        created_at="2026-12-22T12:00:00Z",
        expires_at="2099-01-05T12:00:00Z",
        retention_days=14,
        code_sha=CODE_SHA,
        code_dirty=False,
        dump_file=dump.name,
        dump_sha256=hashlib.sha256(dump_bytes).hexdigest(),
        dump_bytes=len(dump_bytes),
        table_count=3,
        secrets_key_fingerprint=secrets_key_fingerprint(KEY),
        database=parse_database_url(str(settings.database_url)),
    ).to_dict()
    if manifest:
        document.update(manifest)
    manifest_path = tmp_path / "dailytea.manifest.json"
    manifest_path.write_text(json.dumps(document), encoding="utf-8")
    return manifest_path, dump


@pytest.fixture
def backup_tools(monkeypatch: pytest.MonkeyPatch) -> ListRunner:
    runner = ListRunner()

    class State:
        sha = CODE_SHA
        dirty = False

    monkeypatch.setattr(db_backup, "_default_runner", runner)
    monkeypatch.setattr(db_backup, "code_state", lambda: State())
    return runner


@pytest.fixture
def reset_calls(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[Any]]:
    calls: dict[str, list[Any]] = {"preflight": [], "reset": []}

    def preflight(target: Any) -> ResetPreflight:
        calls["preflight"].append(target)
        return ResetPreflight(table_count=3, other_sessions=0)

    def reset(target: Any) -> None:
        calls["reset"].append(target)

    monkeypatch.setattr(reset_dev_db, "preflight", preflight)
    monkeypatch.setattr(reset_dev_db, "reset_database", reset)
    return calls


def run_main(monkeypatch: pytest.MonkeyPatch, settings: Settings, *args: str) -> int:
    monkeypatch.setattr("app.config.load_settings", lambda: settings)
    return reset_dev_db.main(list(args))


def apply_reset(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    manifest: Path | str,
    *,
    flag: str = "--backup-manifest",
) -> int:
    return run_main(
        monkeypatch,
        settings,
        "--apply",
        "--confirm-database",
        "dailytea",
        flag,
        str(manifest),
    )


class FakeResult:
    def __init__(self, row: tuple[Any, ...]) -> None:
        self._row = row

    def one(self) -> tuple[Any, ...]:
        return self._row

    def scalar_one(self) -> Any:
        return self._row[0]


class FakeConnection:
    def __init__(
        self,
        *,
        database: str,
        role: str,
        owner: str,
        tables: int,
        sessions: int,
    ) -> None:
        self.database = database
        self.role = role
        self.owner = owner
        self.tables = tables
        self.sessions = sessions
        self.statements: list[str] = []

    def __enter__(self) -> FakeConnection:
        return self

    def __exit__(self, *_: object) -> bool:
        return False

    def execute(self, statement: Any, params: Any = None) -> FakeResult:
        sql = str(statement)
        self.statements.append(sql)
        if "pg_database" in sql and "datdba" in sql:
            return FakeResult((self.owner, self.role == self.owner))
        if "current_database()" in sql and "current_user" in sql:
            return FakeResult((self.database, self.role))
        if "pg_tables" in sql or "pg_class" in sql:
            return FakeResult((self.tables,))
        if "pg_stat_activity" in sql:
            return FakeResult((self.sessions,))
        raise AssertionError(f"unexpected SQL in reset guard: {sql}")


class FakeEngine:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection
        self.disposed = False

    def connect(self) -> FakeConnection:
        return self.connection

    def dispose(self) -> None:
        self.disposed = True


def use_fake_database(
    monkeypatch: pytest.MonkeyPatch, connection: FakeConnection
) -> tuple[list[str], list[Any], FakeEngine]:
    engine = FakeEngine(connection)
    urls: list[str] = []
    resets: list[Any] = []

    def make_engine(url: Any, **kwargs: Any) -> FakeEngine:
        urls.append(str(url))
        return engine

    def reset(target: Any) -> None:
        resets.append(target)

    monkeypatch.setattr(reset_dev_db, "create_engine", make_engine)
    monkeypatch.setattr(reset_dev_db, "reset_database", reset)
    return urls, resets, engine


def test_development_plan_is_accepted_without_side_effects(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    assert run_main(monkeypatch, settings, "--confirm-database", "dailytea") == 0
    out, err = capsys.readouterr()
    assert "reset plan: database dailytea" in out
    assert err == ""
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


@pytest.mark.parametrize("flag", ["--backup-manifest", "--backup-file"])
def test_verified_backup_passes_and_resets(
    flag: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    manifest_path, dump = write_backup(tmp_path, settings=settings)
    code = apply_reset(monkeypatch, settings, manifest_path, flag=flag)
    assert code == 0
    out, err = capsys.readouterr()
    assert "verified backup:" in out
    assert f"dump_sha256={hashlib.sha256(DUMP_BYTES).hexdigest()}" in out
    assert "reset and migrated development database dailytea" in out
    assert err == ""
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL, dump.read_bytes().decode()):
        assert forbidden not in out and forbidden not in err
    assert len(reset_calls["preflight"]) == 1
    assert len(reset_calls["reset"]) == 1
    assert backup_tools.calls and "--list" in backup_tools.calls[0]


@pytest.mark.parametrize(
    ("settings_kwargs", "confirm"),
    [
        ({"environment": "production"}, "dailytea"),
        ({"environment": "test"}, "dailytea"),
        (
            {
                "database_url": "postgresql://dailytea:pw@db.example.com:5432/dailytea",
                "database_direct_url": "postgresql://dailytea:pw@db.example.com:5432/dailytea",
            },
            "dailytea",
        ),
        (
            {
                "database_url": "postgresql://dailytea:pw@localhost:5432/dailytea_test",
                "database_direct_url": "postgresql://dailytea:pw@localhost:5432/dailytea_test",
            },
            "dailytea_test",
        ),
        (
            {
                "database_url": "postgresql://dailytea:pw@localhost:5432/shared_tea",
                "database_direct_url": "postgresql://dailytea:pw@localhost:5432/shared_tea",
            },
            "shared_tea",
        ),
        (
            {
                "database_url": "postgresql://dailytea:pw@localhost:5432/postgres",
                "database_direct_url": "postgresql://dailytea:pw@localhost:5432/postgres",
            },
            "postgres",
        ),
        ({}, "wrong"),
    ],
)
def test_reset_refuses_wrong_targets_before_inspection_or_reset(
    settings_kwargs: dict[str, Any],
    confirm: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings(**settings_kwargs)
    assert run_main(monkeypatch, settings, "--confirm-database", confirm) == 2
    out, err = capsys.readouterr()
    assert "refused" in err
    for forbidden in (PASSWORD, "pw@"):
        assert forbidden not in out and forbidden not in err
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_reset_refuses_target_before_verifying_backup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    manifest_path, _dump = write_backup(tmp_path)
    settings = make_settings(environment="production")
    code = apply_reset(monkeypatch, settings, manifest_path)
    assert code == 2
    assert "refused" in capsys.readouterr().err
    assert backup_tools.calls == []
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_requires_a_backup_manifest_argument(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    code = run_main(monkeypatch, settings, "--apply", "--confirm-database", "dailytea")
    assert code == 2
    assert "refused" in capsys.readouterr().err
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_refuses_missing_empty_or_non_manifest_backup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    missing = tmp_path / "missing.manifest.json"
    assert apply_reset(monkeypatch, settings, missing) == 2
    empty = tmp_path / "empty.manifest.json"
    empty.write_bytes(b"")
    assert apply_reset(monkeypatch, settings, empty) == 2
    plain = tmp_path / "plain.dump"
    plain.write_bytes(DUMP_BYTES)
    assert apply_reset(monkeypatch, settings, plain) == 2
    out, err = capsys.readouterr()
    assert err.count("refused") >= 3
    assert PASSWORD not in out and PASSWORD not in err
    assert backup_tools.calls == []
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_refuses_tampered_checksum_and_size(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    manifest_path, dump = write_backup(tmp_path, settings=settings)
    dump.write_bytes(b"tampered")
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    dump.write_bytes(DUMP_BYTES)
    write_backup(tmp_path, settings=settings, manifest={"dump_bytes": len(DUMP_BYTES) + 1})
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    out, err = capsys.readouterr()
    assert err.count("refused") >= 2
    for forbidden in (PASSWORD, KEY, ITEM_SENTINEL, "tampered"):
        assert forbidden not in out and forbidden not in err
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_refuses_wrong_key_code_sha_and_archive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    manifest_path, _dump = write_backup(tmp_path)
    other_key = make_settings(secrets_key=OTHER_KEY)
    assert apply_reset(monkeypatch, other_key, manifest_path) == 2
    write_backup(tmp_path, manifest={"code_sha": OTHER_SHA})
    assert apply_reset(monkeypatch, make_settings(), manifest_path) == 2
    write_backup(tmp_path)
    backup_tools.fail = True
    assert apply_reset(monkeypatch, make_settings(), manifest_path) == 2
    out, err = capsys.readouterr()
    assert err.count("refused") >= 3
    for forbidden in (PASSWORD, KEY, OTHER_KEY, ITEM_SENTINEL):
        assert forbidden not in out and forbidden not in err
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_refuses_expired_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    manifest_path, _dump = write_backup(
        tmp_path,
        settings=settings,
        manifest={"created_at": "2000-01-01T00:00:00Z", "expires_at": "2000-01-15T00:00:00Z"},
    )
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    out, err = capsys.readouterr()
    assert "refused" in err
    assert PASSWORD not in out and PASSWORD not in err
    assert backup_tools.calls == []
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_applied_reset_refuses_malformed_or_wrong_database_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
    reset_calls: dict[str, list[Any]],
) -> None:
    settings = make_settings()
    manifest_path, dump = write_backup(tmp_path, settings=settings)
    manifest_path.write_text("{not-json", encoding="utf-8")
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    write_backup(tmp_path, settings=settings, manifest={"dump_file": "../escape.dump"})
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    write_backup(
        tmp_path,
        settings=settings,
        manifest={
            "database": {
                "host": "localhost",
                "port": 5432,
                "database": "other_dailytea",
                "role": "dailytea",
            }
        },
    )
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    dump.unlink()
    write_backup(tmp_path, settings=settings, manifest={"dump_file": "missing.dump"})
    assert apply_reset(monkeypatch, settings, manifest_path) == 2
    out, err = capsys.readouterr()
    assert err.count("refused") >= 4
    assert PASSWORD not in out and PASSWORD not in err
    assert reset_calls["preflight"] == []
    assert reset_calls["reset"] == []


def test_apply_uses_preflight_and_refuses_non_owner_sessions_or_empty_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
) -> None:
    settings = make_settings()
    manifest_path, _dump = write_backup(tmp_path, settings=settings)
    for overrides in (
        {"owner": "other_role"},
        {"sessions": 1},
        {"tables": 0},
        {"role": "other_role"},
    ):
        params: dict[str, Any] = {
            "database": "dailytea",
            "role": "dailytea",
            "owner": "dailytea",
            "tables": 3,
            "sessions": 0,
            **overrides,
        }
        connection = FakeConnection(**params)
        _urls, resets, engine = use_fake_database(monkeypatch, connection)
        assert apply_reset(monkeypatch, settings, manifest_path) == 2
        out, err = capsys.readouterr()
        assert "refused" in err
        assert PASSWORD not in out and PASSWORD not in err
        assert resets == []
        assert engine.disposed
        assert connection.statements


def test_apply_inspects_target_before_resetting_with_verified_backup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
) -> None:
    settings = make_settings()
    manifest_path, _dump = write_backup(tmp_path, settings=settings)
    connection = FakeConnection(
        database="dailytea", role="dailytea", owner="dailytea", tables=3, sessions=0
    )
    urls, resets, engine = use_fake_database(monkeypatch, connection)
    assert apply_reset(monkeypatch, settings, manifest_path) == 0
    out = capsys.readouterr().out
    assert "preflight: tables=3 other_sessions=0" in out
    assert resets and len(resets) == 1
    assert resets[0].identity.database == "dailytea"
    assert engine.disposed
    assert any("postgresql+psycopg://" in url for url in urls)
    joined = " ".join(connection.statements)
    for table in ("pg_database", "pg_tables", "pg_stat_activity"):
        assert table in joined


@pytest.mark.slow
def test_real_scratch_database_preflight_accepts_owned_nonempty_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backup_tools: ListRunner,
) -> None:
    from sqlalchemy import create_engine, text

    from app.db import to_sync_url

    suffix = uuid.uuid4().hex[:12]
    with scratch_database(f"tdt_reset_dev_{suffix}") as url:
        engine = create_engine(to_sync_url(url.render_as_string(hide_password=False)))
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE TABLE reset_probe (id integer PRIMARY KEY)"))
        finally:
            engine.dispose()
        settings = make_settings(
            database_url=url.render_as_string(hide_password=False),
            database_direct_url=url.render_as_string(hide_password=False),
        )
        manifest_path, _dump = write_backup(tmp_path, settings=settings)
        resets: list[Any] = []
        monkeypatch.setattr(reset_dev_db, "reset_database", resets.append)
        monkeypatch.setattr("app.config.load_settings", lambda: settings)
        code = reset_dev_db.main(
            [
                "--apply",
                "--confirm-database",
                str(url.database),
                "--backup-manifest",
                str(manifest_path),
            ]
        )
        out, err = capsys.readouterr()
        assert code == 0, err
        assert "verified backup:" in out
        assert len(resets) == 1
