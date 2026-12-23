"""Local PostgreSQL backup, verify and restore-drill guardrails (Stage 2 B5).

`pg_dump -Fc` writes a private local dump; a JSON manifest binds it to the code
SHA, dump SHA-256, database identity (never a password), table count, retention
expiry and a one-way SECRETS_KEY fingerprint. Verify checks those without
touching a database; restore drills only into a disposable local scratch
database whose name starts with `tdt_restore_` and refuses a wrong key before
running `pg_restore`. Tool stderr is never echoed, so neither secrets nor
restored row content can reach logs.

Run from the repository root:

    uv run python scripts/db_backup.py backup
    uv run python scripts/db_backup.py verify --manifest <path>
    uv run python scripts/db_backup.py restore --manifest <path> --scratch-database <name>
    uv run python scripts/db_backup.py check-reset --confirm-database <name>
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import shutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "backend"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from harness.core import proc  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from app.config import Settings, load_settings  # noqa: E402
from app.core.source_secrets import SecretsUnreadableError, decrypt_secrets  # noqa: E402
from app.db import to_sync_url  # noqa: E402
from app.db_targets import (  # noqa: E402
    DatabaseIdentity,
    TargetRefused,
    preflight_reset_target,
    require_backup_target,
    require_restore_scratch_target,
    validate_reset_target,
)

REPO_ROOT = ROOT
MANIFEST_VERSION = 1
MANIFEST_FORMAT = "pg_dump_custom"
KEY_FINGERPRINT_MESSAGE = b"thedailytea.backup.secrets-key-fingerprint.v1"
TIMEOUT_SECONDS = 300
CHECKSUM_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")


class BackupRefused(RuntimeError):
    """A backup, verification or restore drill was refused safely."""


class BackupDisabled(BackupRefused):
    """Local backup writing is switched off in settings."""


class ManifestInvalid(BackupRefused):
    """The manifest is missing, unreadable, malformed or names a bad file."""


class ChecksumMismatch(BackupRefused):
    """The dump bytes do not match the manifest checksum."""


class WrongSecretsKey(BackupRefused):
    """The current SECRETS_KEY does not match the one the backup was bound to."""


class CodeShaMismatch(BackupRefused):
    """The manifest was bound to a different code SHA."""


class ToolFailed(BackupRefused):
    """pg_dump or pg_restore failed; raw stderr is suppressed."""


class RestoreFailed(BackupRefused):
    """The restored scratch database did not match the manifest."""


@dataclass(frozen=True)
class ToolResult:
    returncode: int
    stdout: str
    stderr: str


ToolRunner = Callable[[list[str], dict[str, str]], ToolResult]


@dataclass(frozen=True)
class CodeState:
    sha: str
    dirty: bool


@dataclass(frozen=True)
class BackupManifest:
    version: int
    created_at: str
    expires_at: str
    retention_days: int
    code_sha: str
    code_dirty: bool
    dump_file: str
    dump_sha256: str
    dump_bytes: int
    table_count: int
    secrets_key_fingerprint: str
    database: DatabaseIdentity
    format: str = MANIFEST_FORMAT

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "retention_days": self.retention_days,
            "code_sha": self.code_sha,
            "code_dirty": self.code_dirty,
            "dump_file": self.dump_file,
            "dump_sha256": self.dump_sha256,
            "dump_bytes": self.dump_bytes,
            "table_count": self.table_count,
            "secrets_key_fingerprint": self.secrets_key_fingerprint,
            "database": self.database.to_manifest(),
            "format": self.format,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> BackupManifest:
        if not isinstance(raw, dict):
            raise ManifestInvalid("backup manifest must be a JSON object")
        if raw.get("version") != MANIFEST_VERSION:
            raise ManifestInvalid("backup manifest version is unsupported")
        if raw.get("format") != MANIFEST_FORMAT:
            raise ManifestInvalid("backup manifest format is unsupported")
        strings = (
            "created_at",
            "expires_at",
            "code_sha",
            "dump_file",
            "dump_sha256",
            "secrets_key_fingerprint",
        )
        for field in strings:
            value = raw.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ManifestInvalid(f"backup manifest field {field} is missing")
        integers = ("retention_days", "dump_bytes", "table_count")
        for field in integers:
            value = raw.get(field)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ManifestInvalid(f"backup manifest field {field} is invalid")
        if not isinstance(raw.get("code_dirty"), bool):
            raise ManifestInvalid("backup manifest field code_dirty is invalid")
        dump_file = str(raw["dump_file"])
        if Path(dump_file).name != dump_file or dump_file in (".", ".."):
            raise ManifestInvalid("backup manifest dump_file must be a plain file name")
        if not CHECKSUM_RE.match(str(raw["dump_sha256"])):
            raise ManifestInvalid("backup manifest dump_sha256 is not a SHA-256 hex digest")
        if not CHECKSUM_RE.match(str(raw["secrets_key_fingerprint"])):
            raise ManifestInvalid(
                "backup manifest secrets_key_fingerprint is not a SHA-256 hex digest"
            )
        try:
            database = DatabaseIdentity.from_manifest(raw.get("database"))
        except ValueError as exc:
            raise ManifestInvalid(str(exc)) from exc
        return cls(
            version=MANIFEST_VERSION,
            created_at=str(raw["created_at"]),
            expires_at=str(raw["expires_at"]),
            retention_days=int(raw["retention_days"]),
            code_sha=str(raw["code_sha"]),
            code_dirty=bool(raw["code_dirty"]),
            dump_file=dump_file,
            dump_sha256=str(raw["dump_sha256"]),
            dump_bytes=int(raw["dump_bytes"]),
            table_count=int(raw["table_count"]),
            secrets_key_fingerprint=str(raw["secrets_key_fingerprint"]),
            database=database,
            format=MANIFEST_FORMAT,
        )


@dataclass(frozen=True)
class BackupResult:
    manifest_path: Path
    dump_path: Path
    manifest: BackupManifest


@dataclass(frozen=True)
class RestoreReadback:
    table_count: int
    secrets_checked: int


@dataclass(frozen=True)
class RestoreResult:
    manifest: BackupManifest
    destination: DatabaseIdentity
    dump_path: Path
    readback: RestoreReadback


Readback = Callable[[str, BackupManifest, Settings], RestoreReadback]


def _default_runner(argv: list[str], env: dict[str, str]) -> ToolResult:
    tool = Path(argv[0]).name
    ran = proc.run(argv, env={**os.environ, **env}, timeout=TIMEOUT_SECONDS)
    if ran.code in (proc.MISSING, proc.UNAVAILABLE):
        raise ToolFailed(f"{tool} could not run")
    if ran.code == proc.TIMEOUT:
        raise ToolFailed(f"{tool} timed out")
    return ToolResult(int(ran.code), str(ran.stdout), str(ran.stderr))


def _invoke(runner: ToolRunner, argv: list[str], env: dict[str, str]) -> ToolResult:
    tool = Path(argv[0]).name
    try:
        return runner(argv, env)
    except OSError as exc:
        raise ToolFailed(f"{tool} could not run") from exc


def secrets_key_fingerprint(secrets_key: str) -> str:
    return hmac.new(
        secrets_key.encode("utf-8"), KEY_FINGERPRINT_MESSAGE, hashlib.sha256
    ).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(repo_root: Path, arguments: Sequence[str]) -> tuple[int, str]:
    git = shutil.which("git")
    if git is None:
        raise BackupRefused("cannot determine code SHA from git")
    ran = proc.run([git, *arguments], cwd=repo_root, timeout=30)
    return int(ran.code), str(ran.stdout)


def code_state(repo_root: Path = REPO_ROOT) -> CodeState:
    code, stdout = _git(repo_root, ["rev-parse", "HEAD"])
    if code != 0 or not stdout.strip():
        raise BackupRefused("cannot determine code SHA from git")
    status_code, status_stdout = _git(repo_root, ["status", "--porcelain", "--untracked-files=no"])
    if status_code != 0:
        raise BackupRefused("cannot determine whether the code tree is dirty")
    return CodeState(sha=stdout.strip(), dirty=bool(status_stdout.strip()))


def _connection_env(url: str) -> dict[str, str]:
    parsed = make_url(url)
    if parsed.host is None or parsed.database is None:
        raise TargetRefused("database URL must name a host and database")
    env = {
        "PGHOST": parsed.host,
        "PGPORT": str(parsed.port or 5432),
        "PGUSER": parsed.username or "",
        "PGDATABASE": parsed.database,
        "PGCONNECT_TIMEOUT": "10",
    }
    if parsed.password:
        env["PGPASSWORD"] = str(parsed.password)
    query_names = {
        "sslmode": "PGSSLMODE",
        "options": "PGOPTIONS",
        "application_name": "PGAPPNAME",
        "sslrootcert": "PGSSLROOTCERT",
        "sslcert": "PGSSLCERT",
        "sslkey": "PGSSLKEY",
    }
    for key, variable in query_names.items():
        value = parsed.query.get(key)
        if isinstance(value, str) and value:
            env[variable] = value
    return env


def _safe_name(value: str) -> str:
    cleaned = SAFE_NAME_RE.sub("_", value).strip("._")
    return cleaned or "database"


def _utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _user_table_count(url: str) -> int:
    try:
        engine = create_engine(to_sync_url(url), connect_args={"connect_timeout": 10})
        try:
            with engine.connect() as connection:
                return int(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM pg_catalog.pg_tables"
                            " WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"
                        )
                    ).scalar_one()
                )
        finally:
            engine.dispose()
    except SQLAlchemyError as exc:
        raise BackupRefused("could not inspect database tables") from exc


def backup_database(
    settings: Settings,
    *,
    target_url: str | None = None,
    output_dir: Path | None = None,
    now: datetime | None = None,
    code_sha: str | None = None,
    code_dirty: bool | None = None,
    table_count: int | None = None,
    runner: ToolRunner | None = None,
) -> BackupResult:
    if not settings.db_backup_enabled:
        raise BackupDisabled("backups are disabled; set DB_BACKUP_ENABLED=true")
    url = target_url or str(settings.database_direct_url)
    identity = require_backup_target(settings, target_url=url)
    directory = Path(output_dir) if output_dir is not None else Path(settings.db_backup_dir)
    if not str(directory).strip() or "://" in str(directory):
        raise BackupRefused("DB_BACKUP_DIR must be a local filesystem path")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory.chmod(0o700)
    if code_sha is None or code_dirty is None:
        state = code_state()
        code_sha = code_sha if code_sha is not None else state.sha
        code_dirty = code_dirty if code_dirty is not None else state.dirty
    created = _utc(now)
    expires = created + timedelta(days=int(settings.db_backup_retention_days))
    stem = (
        f"tdt-{_safe_name(identity.database)}-{created.strftime('%Y%m%dT%H%M%SZ')}-{code_sha[:12]}"
    )
    dump_path = directory / f"{stem}.dump"
    manifest_path = directory / f"{stem}.manifest.json"
    env = _connection_env(url)
    tool = settings.db_backup_pg_dump
    argv = [tool, "--format=custom", "--no-password", "--file", str(dump_path)]
    result = _invoke(runner or _default_runner, argv, env)
    if result.returncode != 0:
        if dump_path.exists():
            dump_path.unlink()
        raise ToolFailed(f"{Path(tool).name} failed with exit code {result.returncode}")
    if not dump_path.is_file() or dump_path.stat().st_size <= 0:
        if dump_path.exists():
            dump_path.unlink()
        raise ToolFailed(f"{Path(tool).name} produced no dump file")
    dump_path.chmod(0o600)
    tables = table_count if table_count is not None else _user_table_count(url)
    manifest = BackupManifest(
        version=MANIFEST_VERSION,
        created_at=_iso(created),
        expires_at=_iso(expires),
        retention_days=int(settings.db_backup_retention_days),
        code_sha=code_sha,
        code_dirty=bool(code_dirty),
        dump_file=dump_path.name,
        dump_sha256=file_sha256(dump_path),
        dump_bytes=dump_path.stat().st_size,
        table_count=int(tables),
        secrets_key_fingerprint=secrets_key_fingerprint(settings.secrets_key.get_secret_value()),
        database=identity,
    )
    manifest_path.write_text(
        json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest_path.chmod(0o600)
    if settings.db_backup_verify_after_dump:
        verify_backup(manifest_path, settings, expected_code_sha=code_sha, runner=runner)
    return BackupResult(manifest_path=manifest_path, dump_path=dump_path, manifest=manifest)


def _read_manifest(manifest_path: Path) -> tuple[Path, BackupManifest]:
    path = Path(manifest_path)
    if not path.is_file():
        raise ManifestInvalid("backup manifest not found")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestInvalid("backup manifest is not valid JSON") from exc
    return path, BackupManifest.from_dict(raw)


def verify_backup(
    manifest_path: Path,
    settings: Settings,
    *,
    expected_code_sha: str | None = None,
    runner: ToolRunner | None = None,
) -> BackupManifest:
    path, manifest = _read_manifest(manifest_path)
    dump_path = path.parent / manifest.dump_file
    if not dump_path.is_file():
        raise ManifestInvalid("backup dump file is missing")
    if dump_path.stat().st_size != manifest.dump_bytes:
        raise ChecksumMismatch("backup dump size does not match its manifest")
    if file_sha256(dump_path) != manifest.dump_sha256:
        raise ChecksumMismatch("backup dump checksum does not match its manifest")
    current_fingerprint = secrets_key_fingerprint(settings.secrets_key.get_secret_value())
    if not hmac.compare_digest(current_fingerprint, manifest.secrets_key_fingerprint):
        raise WrongSecretsKey("SECRETS_KEY does not match this backup")
    expected = expected_code_sha if expected_code_sha is not None else code_state().sha
    if expected != manifest.code_sha:
        raise CodeShaMismatch(
            f"backup code SHA {manifest.code_sha} does not match current code SHA {expected}"
        )
    list_argv = [settings.db_backup_pg_restore, "--list", str(dump_path)]
    listed = _invoke(runner or _default_runner, list_argv, {})
    if listed.returncode != 0:
        raise ToolFailed(
            f"{Path(settings.db_backup_pg_restore).name} --list failed with exit code"
            f" {listed.returncode}"
        )
    return manifest


def read_restored_database(
    scratch_url: str, manifest: BackupManifest, settings: Settings
) -> RestoreReadback:
    try:
        engine = create_engine(to_sync_url(scratch_url), connect_args={"connect_timeout": 10})
        try:
            with engine.connect() as connection:
                tables = int(
                    connection.execute(
                        text(
                            "SELECT count(*) FROM pg_catalog.pg_tables"
                            " WHERE schemaname NOT IN ('pg_catalog', 'information_schema')"
                        )
                    ).scalar_one()
                )
                if tables != manifest.table_count:
                    raise RestoreFailed(
                        f"restored table count {tables} != manifest count {manifest.table_count}"
                    )
                secrets_checked = 0
                has_sources = bool(
                    connection.execute(
                        text("SELECT to_regclass('public.sources') IS NOT NULL")
                    ).scalar_one()
                )
                if has_sources:
                    rows = (
                        connection.execute(
                            text(
                                "SELECT secrets_encrypted FROM sources"
                                " WHERE secrets_encrypted IS NOT NULL"
                            )
                        )
                        .scalars()
                        .all()
                    )
                    key = settings.secrets_key.get_secret_value()
                    for raw in rows:
                        try:
                            decrypt_secrets(bytes(raw), key=key)
                        except SecretsUnreadableError as exc:
                            raise WrongSecretsKey(
                                "restored source secrets do not decrypt with this SECRETS_KEY"
                            ) from exc
                        secrets_checked += 1
                return RestoreReadback(table_count=tables, secrets_checked=secrets_checked)
        finally:
            engine.dispose()
    except SQLAlchemyError as exc:
        raise RestoreFailed("could not read restored scratch database") from exc


def restore_drill(
    manifest_path: Path,
    settings: Settings,
    *,
    scratch_url: str,
    expected_code_sha: str | None = None,
    runner: ToolRunner | None = None,
    readback: Readback | None = None,
) -> RestoreResult:
    _path, preview = _read_manifest(manifest_path)
    destination = require_restore_scratch_target(
        environment=str(settings.environment),
        destination_url=scratch_url,
        source=preview.database,
    )
    manifest = verify_backup(
        manifest_path,
        settings,
        expected_code_sha=expected_code_sha,
        runner=runner,
    )
    dump_path = Path(manifest_path).parent / manifest.dump_file
    env = _connection_env(scratch_url)
    tool = settings.db_backup_pg_restore
    argv = [
        tool,
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--single-transaction",
        "--no-password",
        "--dbname",
        destination.database,
        str(dump_path),
    ]
    result = _invoke(runner or _default_runner, argv, env)
    if result.returncode != 0:
        raise ToolFailed(f"{Path(tool).name} failed with exit code {result.returncode}")
    reader = readback if readback is not None else read_restored_database
    restored = reader(scratch_url, manifest, settings)
    if restored.table_count != manifest.table_count:
        raise RestoreFailed(
            f"restored table count {restored.table_count} != manifest count {manifest.table_count}"
        )
    return RestoreResult(
        manifest=manifest,
        destination=destination,
        dump_path=dump_path,
        readback=restored,
    )


def _scratch_url(settings: Settings, scratch_database: str) -> str:
    parsed = make_url(str(settings.database_url))
    return parsed.set(database=scratch_database).render_as_string(hide_password=False)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scripts/db_backup.py",
        description="Local PostgreSQL backup, verify and restore-drill guardrails.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backup", help="write a pg_dump -Fc dump and JSON manifest")
    verify = sub.add_parser("verify", help="verify manifest, checksum, code SHA, key and archive")
    verify.add_argument("--manifest", type=Path, required=True)
    restore = sub.add_parser(
        "restore", help="restore a verified dump into a tdt_restore_ scratch database"
    )
    restore.add_argument("--manifest", type=Path, required=True)
    restore.add_argument("--scratch-database", required=True)
    check_reset = sub.add_parser(
        "check-reset",
        help="validate and preflight a development reset target without changing data",
    )
    check_reset.add_argument("--confirm-database", required=True)
    return parser


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    current = settings if settings is not None else load_settings()
    try:
        if args.command == "backup":
            result = backup_database(current)
            manifest = result.manifest
            print(f"manifest: {result.manifest_path}")
            print(
                f"backup: {result.dump_path.name} bytes={manifest.dump_bytes}"
                f" sha256={manifest.dump_sha256}"
            )
            print(
                f"database: {manifest.database.label()}"
                f" code_sha={manifest.code_sha} expires_at={manifest.expires_at}"
            )
            return 0
        if args.command == "verify":
            manifest = verify_backup(args.manifest, current)
            print(
                f"verified: {args.manifest} database={manifest.database.label()}"
                f" code_sha={manifest.code_sha} dump_sha256={manifest.dump_sha256}"
            )
            return 0
        if args.command == "check-reset":
            target = validate_reset_target(
                environment=str(current.environment),
                database_url=str(current.database_url),
                direct_url=str(current.database_direct_url or current.database_url),
                confirm_database=args.confirm_database,
                test_database_url=str(current.test_database_url)
                if current.test_database_url
                else None,
            )
            url = str(current.database_direct_url or current.database_url)
            try:
                engine = create_engine(to_sync_url(url), connect_args={"connect_timeout": 10})
                try:
                    with engine.connect() as connection:
                        preflight = preflight_reset_target(connection, target.identity)
                finally:
                    engine.dispose()
            except SQLAlchemyError as exc:
                raise TargetRefused(
                    "reset check refused: could not inspect target database"
                ) from exc
            print(
                f"reset check: {target.identity.label()} tables={preflight.table_count}"
                f" other_sessions={preflight.other_sessions}"
            )
            return 0
        scratch_url = _scratch_url(current, args.scratch_database)
        restored = restore_drill(args.manifest, current, scratch_url=scratch_url)
        print(
            f"restored: {args.manifest} into scratch {restored.destination.database}"
            f" tables={restored.readback.table_count}"
            f" secrets_checked={restored.readback.secrets_checked}"
        )
        return 0
    except (BackupRefused, TargetRefused) as exc:
        print(f"backup refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
