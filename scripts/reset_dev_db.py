from __future__ import annotations

import argparse
import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
REFUSED_DATABASES = frozenset({"postgres", "template0", "template1"})


class ResetRefused(RuntimeError):
    pass


@dataclass(frozen=True)
class DevTarget:
    database: str
    database_url: str
    direct_url: str
    backup_file: Path | None = None


def validate_target(
    *,
    environment: str,
    database_url: str,
    direct_url: str,
    confirm_database: str,
    backup_file: Path | None = None,
    apply: bool = False,
) -> DevTarget:
    if environment != "development":
        raise ResetRefused("reset is allowed only when ENVIRONMENT=development")
    if not database_url or not direct_url:
        raise ResetRefused("both DATABASE_URL and DATABASE_DIRECT_URL are required")
    url = make_url(database_url)
    direct = make_url(direct_url)
    if url.host not in LOCAL_HOSTS or direct.host not in LOCAL_HOSTS:
        raise ResetRefused("reset target must be a local PostgreSQL host")
    if url.database is None or direct.database is None:
        raise ResetRefused("reset target must name a database")
    if url.database != direct.database or url.host != direct.host or url.port != direct.port:
        raise ResetRefused("DATABASE_URL and DATABASE_DIRECT_URL must name the same database")
    name = str(url.database)
    lowered = name.lower()
    if (
        name in REFUSED_DATABASES
        or lowered.endswith("_test")
        or "test" in lowered
        or "prod" in lowered
    ):
        raise ResetRefused(
            "reset target must be a development database, not a test or production one"
        )
    if not confirm_database or confirm_database != name:
        raise ResetRefused("pass --confirm-database with the exact development database name")
    if apply:
        if backup_file is None:
            raise ResetRefused("--backup-file is required before an applied reset")
        if not backup_file.is_file() or backup_file.stat().st_size == 0:
            raise ResetRefused("backup file must exist and be non-empty")
    return DevTarget(
        database=name,
        database_url=database_url,
        direct_url=direct_url,
        backup_file=backup_file,
    )


def backup_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def reset_database(target: DevTarget) -> None:
    url = make_url(target.database_url)
    admin = url.set(database="postgres")
    engine = create_engine(admin, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{target.database}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{target.database}"'))
    finally:
        engine.dispose()
    env = {
        **os.environ,
        "DATABASE_URL": target.database_url,
        "DATABASE_DIRECT_URL": target.direct_url,
        "ENVIRONMENT": "development",
    }
    result = proc.run(
        [sys.executable, str(ROOT / "scripts" / "migrate.py")],
        cwd=ROOT,
        env=env,
    )
    if result.code != 0:
        raise ResetRefused(f"migration failed after reset: {str(result.stderr).strip()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reset a positively identified local development database."
    )
    parser.add_argument(
        "--apply", action="store_true", help="drop and recreate the confirmed dev database"
    )
    parser.add_argument("--confirm-database", default="", help="exact dev database name")
    parser.add_argument("--backup-file", type=Path, default=None)
    args = parser.parse_args(argv)
    from app.config import load_settings

    settings = load_settings()
    try:
        target = validate_target(
            environment=settings.environment,
            database_url=str(settings.database_url),
            direct_url=str(settings.database_direct_url),
            confirm_database=args.confirm_database,
            backup_file=args.backup_file,
            apply=args.apply,
        )
    except ResetRefused as exc:
        print(f"reset refused: {exc}", file=sys.stderr)
        return 2
    if not args.apply:
        print(f"reset plan: database {target.database} on local development host")
        print("re-run with --apply --backup-file <private dump> to drop and recreate it")
        return 0
    digest = backup_digest(target.backup_file) if target.backup_file is not None else ""
    print(f"backup sha256: {digest}")
    reset_database(target)
    print(f"reset and migrated development database {target.database}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
