"""Database target classification and refusal guards (Stage 2 B5/reset).

One owner for deciding whether a PostgreSQL URL is a positively identified
development, disposable test, production, shared or empty target. Backup and
restore use it directly; destructive dev reset policy lives here so any reset
runner can share the same refusals without printing a URL password.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
REFUSED_SYSTEM_DATABASES = frozenset({"postgres", "template0", "template1"})
SCRATCH_RESTORE_PREFIX = "tdt_restore_"


class TargetKind(StrEnum):
    DEV = "dev"
    TEST = "test"
    PRODUCTION = "production"
    SHARED = "shared"
    EMPTY = "empty"
    AMBIGUOUS = "ambiguous"


class TargetRefused(RuntimeError):
    """A database target is not positively identified for the asked action."""


class ResetRefused(TargetRefused):
    """A destructive development reset was refused before touching anything."""


@dataclass(frozen=True)
class DatabaseIdentity:
    """Connection identity without credentials: safe to print and store."""

    host: str
    port: int
    database: str
    role: str

    def label(self) -> str:
        return f"{self.role}@{self.host}:{self.port}/{self.database}"

    def to_manifest(self) -> dict[str, str | int]:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "role": self.role,
        }

    @classmethod
    def from_manifest(cls, raw: Any) -> DatabaseIdentity:
        if not isinstance(raw, dict):
            raise ValueError("manifest database identity must be an object")
        host = raw.get("host")
        port = raw.get("port")
        database = raw.get("database")
        role = raw.get("role")
        if not all(isinstance(v, str) and v for v in (host, database, role)):
            raise ValueError("manifest database identity is incomplete")
        if not isinstance(port, int) or isinstance(port, bool):
            raise ValueError("manifest database port must be an integer")
        return cls(host=str(host), port=port, database=str(database), role=str(role))


BackupVerifier = Callable[[Path, DatabaseIdentity], None]


@dataclass(frozen=True)
class TargetAssessment:
    kind: TargetKind
    identity: DatabaseIdentity | None
    reason: str


@dataclass(frozen=True)
class ResetTarget:
    identity: DatabaseIdentity
    database_url: str
    direct_url: str
    backup_file: Path | None = None


@dataclass(frozen=True)
class ResetPreflight:
    table_count: int
    other_sessions: int


def parse_database_url(url: str | URL) -> DatabaseIdentity:
    raw = str(url).strip()
    if not raw:
        raise TargetRefused("database URL is empty")
    try:
        parsed = make_url(raw)
    except (ArgumentError, ValueError) as exc:
        raise TargetRefused("database URL is invalid") from exc
    if not parsed.drivername.startswith("postgresql"):
        raise TargetRefused("database URL must be PostgreSQL")
    host = (parsed.host or "").strip()
    database = (parsed.database or "").strip()
    role = (parsed.username or "").strip()
    if not host or not database or not role:
        raise TargetRefused("database URL must name a host, database and role")
    return DatabaseIdentity(host=host, port=parsed.port or 5432, database=database, role=role)


def _environment_name(environment: object) -> str:
    return str(getattr(environment, "value", environment)).strip().lower()


def same_database(left: DatabaseIdentity, right: DatabaseIdentity) -> bool:
    local_pair = left.host in LOCAL_HOSTS and right.host in LOCAL_HOSTS
    return (
        (left.host == right.host or local_pair)
        and left.port == right.port
        and left.database == right.database
    )


def classify_target(
    *,
    environment: str,
    database_url: str,
    test_database_url: str | None = None,
) -> TargetAssessment:
    raw = (database_url or "").strip()
    if not raw:
        return TargetAssessment(TargetKind.EMPTY, None, "database URL is empty")
    try:
        identity = parse_database_url(raw)
    except TargetRefused as exc:
        return TargetAssessment(TargetKind.AMBIGUOUS, None, str(exc))
    lowered = identity.database.lower()
    if identity.database in REFUSED_SYSTEM_DATABASES:
        return TargetAssessment(
            TargetKind.AMBIGUOUS, identity, "system database is not an app target"
        )
    env = _environment_name(environment)
    if env == "production":
        return TargetAssessment(TargetKind.PRODUCTION, identity, "ENVIRONMENT=production")
    if env == "test":
        return TargetAssessment(TargetKind.TEST, identity, "ENVIRONMENT=test")
    if env != "development":
        return TargetAssessment(TargetKind.AMBIGUOUS, identity, f"unknown ENVIRONMENT={env!r}")
    if identity.host not in LOCAL_HOSTS:
        return TargetAssessment(TargetKind.SHARED, identity, "database host is not local")
    if "shared" in lowered:
        return TargetAssessment(TargetKind.SHARED, identity, "database name marks a shared target")
    if "prod" in lowered:
        return TargetAssessment(TargetKind.PRODUCTION, identity, "database name marks production")
    if "test" in lowered:
        return TargetAssessment(
            TargetKind.TEST, identity, "database name marks a disposable test target"
        )
    if test_database_url:
        try:
            configured_test = parse_database_url(test_database_url)
        except TargetRefused:
            configured_test = None
        if configured_test is not None and same_database(identity, configured_test):
            return TargetAssessment(TargetKind.TEST, identity, "database is TEST_DATABASE_URL")
    return TargetAssessment(TargetKind.DEV, identity, "local development database")


def _refuse(kind: TargetKind, assessment: TargetAssessment, action: str) -> TargetRefused:
    return TargetRefused(f"{action} refused for a {kind.value} target: {assessment.reason}")


def require_backup_target(settings: Any, *, target_url: str | None = None) -> DatabaseIdentity:
    url = (
        target_url
        if target_url is not None
        else str(
            getattr(settings, "database_direct_url", None) or getattr(settings, "database_url", "")
        )
    )
    test_url = getattr(settings, "test_database_url", None)
    assessment = classify_target(
        environment=str(getattr(settings, "environment", "")),
        database_url=url,
        test_database_url=str(test_url) if test_url else None,
    )
    env = _environment_name(getattr(settings, "environment", ""))
    allowed = (assessment.kind is TargetKind.DEV and env == "development") or (
        assessment.kind is TargetKind.PRODUCTION and env == "production"
    )
    if not allowed or assessment.identity is None:
        raise _refuse(assessment.kind, assessment, "backup")
    return assessment.identity


def require_restore_scratch_target(
    *,
    environment: str,
    destination_url: str,
    source: DatabaseIdentity,
) -> DatabaseIdentity:
    env = _environment_name(environment)
    if env == "production":
        raise TargetRefused("restore drill refused: ENVIRONMENT=production")
    if env not in ("development", "test"):
        raise TargetRefused(f"restore drill refused: unknown ENVIRONMENT={env!r}")
    if not (destination_url or "").strip():
        raise TargetRefused("restore drill refused: destination URL is empty")
    try:
        destination = parse_database_url(destination_url)
    except TargetRefused as exc:
        raise TargetRefused(f"restore drill refused: {exc}") from exc
    if destination.host not in LOCAL_HOSTS:
        raise TargetRefused("restore drill refused: destination host is not local")
    if not destination.database.startswith(SCRATCH_RESTORE_PREFIX):
        raise TargetRefused(
            f"restore drill refused: destination database must start with {SCRATCH_RESTORE_PREFIX}"
        )
    if len(destination.database) <= len(SCRATCH_RESTORE_PREFIX):
        raise TargetRefused("restore drill refused: destination scratch database needs a suffix")
    if "prod" in destination.database.lower():
        raise TargetRefused("restore drill refused: destination name marks production")
    if same_database(destination, source):
        raise TargetRefused("restore drill refused: destination is the backup source database")
    return destination


def validate_reset_target(
    *,
    environment: str,
    database_url: str,
    direct_url: str,
    confirm_database: str,
    backup_file: Path | None = None,
    apply: bool = False,
    backup_verifier: BackupVerifier | None = None,
    test_database_url: str | None = None,
) -> ResetTarget:
    env = _environment_name(environment)
    if env != "development":
        raise ResetRefused("reset is allowed only when ENVIRONMENT=development")
    if not (database_url or "").strip() or not (direct_url or "").strip():
        raise ResetRefused("both DATABASE_URL and DATABASE_DIRECT_URL are required")
    for label, url in (("DATABASE_URL", database_url), ("DATABASE_DIRECT_URL", direct_url)):
        assessment = classify_target(
            environment=env, database_url=url, test_database_url=test_database_url
        )
        if assessment.kind is not TargetKind.DEV:
            raise ResetRefused(
                f"reset refused for {label}: {assessment.kind.value} target ({assessment.reason})"
            )
    app_identity = parse_database_url(database_url)
    direct_identity = parse_database_url(direct_url)
    if not same_database(app_identity, direct_identity):
        raise ResetRefused("DATABASE_URL and DATABASE_DIRECT_URL must name the same database")
    name = app_identity.database
    if not confirm_database or confirm_database != name:
        raise ResetRefused("pass --confirm-database with the exact development database name")
    if apply:
        if backup_file is None:
            raise ResetRefused("a backup manifest is required before an applied reset")
        if not backup_file.is_file() or backup_file.stat().st_size == 0:
            raise ResetRefused("backup manifest must exist and be non-empty")
        if backup_verifier is None:
            raise ResetRefused("applied reset requires a verified backup manifest")
        backup_verifier(backup_file, app_identity)
    return ResetTarget(
        identity=app_identity,
        database_url=database_url,
        direct_url=direct_url,
        backup_file=backup_file,
    )


def preflight_reset_target(connection: Connection, identity: DatabaseIdentity) -> ResetPreflight:
    try:
        current = connection.execute(text("SELECT current_database(), current_user")).one()
        database, role = str(current[0]), str(current[1])
        if database != identity.database or role != identity.role:
            raise ResetRefused(
                "reset refused: connection identity does not match the confirmed target"
            )
        owner_row = connection.execute(
            text(
                "SELECT pg_get_userbyid(d.datdba),"
                " (pg_get_userbyid(d.datdba) = current_user)"
                " FROM pg_database d WHERE d.datname = current_database()"
            )
        ).one()
        owner, is_owner = str(owner_row[0]), bool(owner_row[1])
        if not is_owner:
            raise ResetRefused(
                f"reset refused: connected role {role} does not own target database (owner {owner})"
            )
        tables = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM pg_catalog.pg_tables"
                    " WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"
                )
            ).scalar_one()
        )
        if tables <= 0:
            raise ResetRefused("reset refused: target database is empty")
        sessions = int(
            connection.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = current_database()"
                    " AND pid <> pg_backend_pid()"
                    " AND backend_type = 'client backend'"
                )
            ).scalar_one()
        )
        if sessions > 0:
            raise ResetRefused("reset refused: other client sessions share the target database")
        return ResetPreflight(table_count=tables, other_sessions=sessions)
    except SQLAlchemyError as exc:
        raise ResetRefused("reset refused: could not inspect target database") from exc
