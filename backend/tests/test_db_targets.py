"""Database target classification and refusal guards (Stage 2 B5/reset)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy import Connection

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.db_targets import (
    DatabaseIdentity,
    ResetRefused,
    TargetKind,
    TargetRefused,
    classify_target,
    parse_database_url,
    preflight_reset_target,
    require_backup_target,
    require_restore_scratch_target,
    same_database,
    validate_reset_target,
)

KEY = "k" * MIN_SECRETS_KEY_BYTES
DEV_URL = "postgresql://dailytea:s3cret-pw@localhost:5432/dailytea"
TEST_URL = "postgresql://dailytea:s3cret-pw@localhost:5432/dailytea_test"


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": DEV_URL,
        "secrets_key": KEY,
        "environment": "development",
        "allowed_origins": "https://tea.example.com",
        "test_database_url": None,
    }
    if overrides.get("environment") == "production":
        base["database_direct_url"] = "postgresql://dailytea:direct-pw@localhost:5433/dailytea"
    return Settings(**{**base, **overrides})


def assessment(**kwargs: Any):
    defaults: dict[str, Any] = {
        "environment": "development",
        "database_url": DEV_URL,
    }
    return classify_target(**{**defaults, **kwargs})


def test_parse_database_url_keeps_identity_without_the_password() -> None:
    identity = parse_database_url(DEV_URL)
    assert identity == DatabaseIdentity(
        host="localhost", port=5432, database="dailytea", role="dailytea"
    )
    assert "s3cret-pw" not in identity.label()
    assert identity.label() == "dailytea@localhost:5432/dailytea"


def test_loopback_aliases_name_the_same_database() -> None:
    localhost = parse_database_url("postgresql://u:p@localhost:5432/dailytea")
    loopback = parse_database_url("postgresql://u:p@127.0.0.1:5432/dailytea")
    other_port = parse_database_url("postgresql://u:p@localhost:5433/dailytea")
    assert same_database(localhost, loopback)
    assert not same_database(localhost, other_port)


def test_development_local_target_is_dev() -> None:
    result = assessment()
    assert result.kind is TargetKind.DEV
    assert result.identity is not None
    assert result.identity.database == "dailytea"


@pytest.mark.parametrize(
    ("environment", "url", "kind"),
    [
        ("production", DEV_URL, TargetKind.PRODUCTION),
        ("production", "postgresql://u:p@localhost:5432/dailytea_test", TargetKind.PRODUCTION),
        ("test", DEV_URL, TargetKind.TEST),
        ("development", "postgresql://u:p@localhost:5432/dailytea_test", TargetKind.TEST),
        ("development", "postgresql://u:p@localhost:5432/contest", TargetKind.TEST),
        ("development", "postgresql://u:p@localhost:5432/test_tea", TargetKind.TEST),
        ("development", "postgresql://u:p@localhost:5432/dailytea_prod", TargetKind.PRODUCTION),
        ("development", "postgresql://u:p@localhost:5432/production", TargetKind.PRODUCTION),
        ("development", "postgresql://u:p@db.example.com:5432/dailytea", TargetKind.SHARED),
        ("development", "postgresql://u:p@localhost:5432/shared_tea", TargetKind.SHARED),
        ("development", "postgresql://u:p@localhost:5432/postgres", TargetKind.AMBIGUOUS),
        ("development", "", TargetKind.EMPTY),
        ("development", "   ", TargetKind.EMPTY),
        ("development", "not-a-url", TargetKind.AMBIGUOUS),
        ("development", "mysql://u:p@localhost:3306/dailytea", TargetKind.AMBIGUOUS),
        ("development", "postgresql://localhost:5432/", TargetKind.AMBIGUOUS),
        ("development", "postgresql://u:p@localhost:5432", TargetKind.AMBIGUOUS),
        ("staging", DEV_URL, TargetKind.AMBIGUOUS),
    ],
)
def test_target_classification_separates_dev_test_prod_shared_and_empty(
    environment: str, url: str, kind: TargetKind
) -> None:
    assert assessment(environment=environment, database_url=url).kind is kind


def test_configured_test_database_is_classified_test_even_with_a_plain_name() -> None:
    result = assessment(
        database_url="postgresql://u:p@localhost:5432/dailytea_spec",
        test_database_url="postgresql://u:p@localhost:5432/dailytea_spec",
    )
    assert result.kind is TargetKind.TEST


def test_backup_allows_positive_dev_and_production_but_refuses_others() -> None:
    settings = make_settings()
    identity = require_backup_target(settings)
    assert identity.database == "dailytea"
    assert require_backup_target(make_settings(environment="production")).database == "dailytea"
    for overrides in (
        {"database_url": TEST_URL},
        {"database_url": "postgresql://u:p@db.example.com:5432/dailytea"},
        {"database_url": "postgresql://u:p@localhost:5432/dailytea_prod"},
    ):
        with pytest.raises(TargetRefused) as caught:
            require_backup_target(make_settings(**overrides))
        assert "s3cret-pw" not in str(caught.value)
    for target_url in ("", "not-a-url", "postgresql://u:p@localhost:5432/dailytea_test"):
        with pytest.raises(TargetRefused):
            require_backup_target(settings, target_url=target_url)


def test_restore_scratch_target_must_be_local_disposable_and_not_the_source() -> None:
    source = parse_database_url(DEV_URL)
    scratch = "postgresql://dailytea:s3cret-pw@localhost:5432/tdt_restore_drill"
    destination = require_restore_scratch_target(
        environment="development", destination_url=scratch, source=source
    )
    assert destination.database == "tdt_restore_drill"
    for environment, url in (
        ("production", scratch),
        ("development", "postgresql://u:p@db.example.com:5432/tdt_restore_x"),
        ("development", "postgresql://u:p@localhost:5432/dailytea"),
        ("development", "postgresql://u:p@localhost:5432/dailytea_prod"),
        ("development", "postgresql://u:p@localhost:5432/dailytea_test"),
        ("development", "postgresql://u:p@localhost:5432/tdt_restore_"),
    ):
        with pytest.raises(TargetRefused):
            require_restore_scratch_target(
                environment=environment, destination_url=url, source=source
            )


def test_reset_target_accepts_exact_confirmed_local_dev_target(tmp_path: Path) -> None:
    backup = tmp_path / "backup.dump"
    backup.write_bytes(b"PGDMP")
    target = validate_reset_target(
        environment="development",
        database_url=DEV_URL,
        direct_url=DEV_URL,
        confirm_database="dailytea",
    )
    assert target.identity.database == "dailytea"
    seen: list[tuple[Path, DatabaseIdentity]] = []

    def verify(path: Path, identity: DatabaseIdentity) -> None:
        seen.append((path, identity))

    applied = validate_reset_target(
        environment="development",
        database_url=DEV_URL,
        direct_url=DEV_URL,
        confirm_database="dailytea",
        backup_file=backup,
        apply=True,
        backup_verifier=verify,
    )
    assert applied.backup_file == backup
    assert seen == [(backup, target.identity)]


@pytest.mark.parametrize(
    "override",
    [
        {"environment": "production"},
        {"environment": "test"},
        {"database_url": "", "direct_url": ""},
        {"database_url": "postgresql://u:p@db.example.com:5432/dailytea"},
        {"direct_url": "postgresql://u:p@db.example.com:5432/dailytea"},
        {
            "database_url": "postgresql://u:p@localhost:5432/dailytea_test",
            "direct_url": "postgresql://u:p@localhost:5432/dailytea_test",
            "confirm_database": "dailytea_test",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/dailytea_prod",
            "direct_url": "postgresql://u:p@localhost:5432/dailytea_prod",
            "confirm_database": "dailytea_prod",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/postgres",
            "direct_url": "postgresql://u:p@localhost:5432/postgres",
            "confirm_database": "postgres",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/shared_tea",
            "direct_url": "postgresql://u:p@localhost:5432/shared_tea",
            "confirm_database": "shared_tea",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/dailytea",
            "direct_url": "postgresql://u:p@localhost:5432/other",
        },
        {"confirm_database": "wrong"},
        {"confirm_database": "DailyTea"},
        {"confirm_database": ""},
        {"test_database_url": DEV_URL},
    ],
)
def test_reset_refuses_empty_ambiguous_test_prod_shared_or_wrong_confirmation(
    override: dict[str, str],
) -> None:
    params: dict[str, Any] = {
        "environment": "development",
        "database_url": DEV_URL,
        "direct_url": DEV_URL,
        "confirm_database": "dailytea",
        **override,
    }
    with pytest.raises(ResetRefused) as caught:
        validate_reset_target(**params)
    assert "s3cret-pw" not in str(caught.value)


def test_applied_reset_requires_existing_non_empty_verified_backup(tmp_path: Path) -> None:
    base: dict[str, Any] = {
        "environment": "development",
        "database_url": DEV_URL,
        "direct_url": DEV_URL,
        "confirm_database": "dailytea",
        "apply": True,
    }
    calls: list[tuple[Path, DatabaseIdentity]] = []

    def verify(path: Path, identity: DatabaseIdentity) -> None:
        calls.append((path, identity))

    with pytest.raises(ResetRefused):
        validate_reset_target(**base, backup_verifier=verify)
    missing = tmp_path / "missing.dump"
    with pytest.raises(ResetRefused):
        validate_reset_target(**base, backup_file=missing, backup_verifier=verify)
    empty = tmp_path / "empty.dump"
    empty.write_bytes(b"")
    with pytest.raises(ResetRefused):
        validate_reset_target(**base, backup_file=empty, backup_verifier=verify)
    assert calls == []
    backup = tmp_path / "backup.dump"
    backup.write_bytes(b"PGDMP")
    with pytest.raises(ResetRefused):
        validate_reset_target(**base, backup_file=backup)

    def refuse(path: Path, identity: DatabaseIdentity) -> None:
        raise ResetRefused("backup verification refused")

    with pytest.raises(ResetRefused):
        validate_reset_target(**base, backup_file=backup, backup_verifier=refuse)


class FakeResult:
    def __init__(self, row: tuple[Any, ...]) -> None:
        self._row = row

    def one(self) -> tuple[Any, ...]:
        return self._row

    def scalar_one(self) -> Any:
        return self._row[0]


class FakeConnection:
    def __init__(self, *, database: str, role: str, owner: str, tables: int, sessions: int) -> None:
        self.database = database
        self.role = role
        self.owner = owner
        self.tables = tables
        self.sessions = sessions
        self.statements: list[str] = []

    def execute(self, statement: Any, params: dict[str, Any] | None = None) -> FakeResult:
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
        raise AssertionError(f"unexpected SQL in guard test: {sql}")

    def as_connection(self) -> Connection:
        return cast(Connection, self)


def _preflight(connection: FakeConnection, identity: DatabaseIdentity) -> Any:
    return preflight_reset_target(connection.as_connection(), identity)


def test_preflight_refuses_wrong_database_wrong_role_empty_and_shared_targets() -> None:
    identity = parse_database_url(DEV_URL)
    good = FakeConnection(
        database="dailytea", role="dailytea", owner="dailytea", tables=3, sessions=0
    )
    result = _preflight(good, identity)
    assert result.table_count == 3
    for overrides in (
        {"database": "other"},
        {"role": "other"},
        {"owner": "other"},
        {"tables": 0},
        {"sessions": 1},
    ):
        params: dict[str, Any] = {
            "database": "dailytea",
            "role": "dailytea",
            "owner": "dailytea",
            "tables": 3,
            "sessions": 0,
            **overrides,
        }
        with pytest.raises(ResetRefused):
            _preflight(FakeConnection(**params), identity)
