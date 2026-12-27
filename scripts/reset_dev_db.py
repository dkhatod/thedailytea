"""Reset a positively identified local development database.

Target classification and preflight refusal are owned by `backend/app/db_targets.py`; this
script only runs the CLI and the drop/create/migrate steps after that shared guard passes.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

from app.db import to_sync_url  # noqa: E402
from app.db_targets import (  # noqa: E402
    ResetRefused,
    ResetTarget,
    TargetRefused,
    preflight_reset_target,
    validate_reset_target,
)


def backup_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def preflight(target: ResetTarget) -> None:
    engine = create_engine(to_sync_url(target.direct_url), connect_args={"connect_timeout": 10})
    try:
        with engine.connect() as connection:
            preflight_reset_target(connection, target.identity)
    except SQLAlchemyError as exc:
        raise ResetRefused("reset refused: could not inspect target database") from exc
    finally:
        engine.dispose()


def reset_database(target: ResetTarget) -> None:
    admin = make_url(to_sync_url(target.direct_url)).set(database="postgres")
    engine = create_engine(admin, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(
                text(f'DROP DATABASE IF EXISTS "{target.identity.database}" WITH (FORCE)')
            )
            connection.execute(text(f'CREATE DATABASE "{target.identity.database}"'))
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
    test_url = getattr(settings, "test_database_url", None)
    try:
        target = validate_reset_target(
            environment=str(settings.environment),
            database_url=str(settings.database_url),
            direct_url=str(settings.database_direct_url or settings.database_url),
            confirm_database=args.confirm_database,
            backup_file=args.backup_file,
            apply=args.apply,
            test_database_url=str(test_url) if test_url else None,
        )
        if not args.apply:
            print(f"reset plan: database {target.identity.database} on local development host")
            print("re-run with --apply --backup-file <private dump> to drop and recreate it")
            return 0
        preflight(target)
        digest = backup_digest(target.backup_file) if target.backup_file is not None else ""
        print(f"backup sha256: {digest}")
        reset_database(target)
    except TargetRefused as exc:
        print(f"reset refused: {exc}", file=sys.stderr)
        return 2
    print(f"reset and migrated development database {target.identity.database}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
