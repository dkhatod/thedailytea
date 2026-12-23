"""Check erased-row tombstones around backup and restored scratch databases."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Connection, create_engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.db import to_sync_url
from app.services.account_erase import reconcile_tombstones, tombstoned_row_counts
from app.services.erasure_log import (
    tombstoned_user_ids,
    validate_tombstone_path,
)
from scripts.backup.manifest import BackupRefused, ResidualErasedData, RestoreFailed

CONNECT_TIMEOUT_SECONDS = 10


def _engine(url: str):
    return create_engine(
        to_sync_url(url), connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS}
    )


def erasure_user_ids(settings: Settings) -> tuple[str, ...]:
    path = validate_tombstone_path(
        Path(settings.db_erasure_tombstone_file), backup_dir=Path(settings.db_backup_dir)
    )
    return tombstoned_user_ids(path)


def assert_backup_source_clean(database_url: str, settings: Settings) -> int:
    user_ids = erasure_user_ids(settings)
    if not user_ids:
        return 0
    engine = _engine(database_url)
    try:
        with engine.connect() as connection:
            counts = tombstoned_row_counts(connection, user_ids)
    except SQLAlchemyError as exc:
        raise BackupRefused("could not check tombstoned rows in backup source") from exc
    finally:
        engine.dispose()
    remaining = sum(counts.values())
    if remaining:
        raise ResidualErasedData(
            "live database still contains erased account rows; complete erase before backup"
        )
    return len(user_ids)


def reconcile_restored_database(scratch_url: str, settings: Settings) -> tuple[int, int]:
    user_ids = erasure_user_ids(settings)
    if not user_ids:
        return 0, 0
    engine = _engine(scratch_url)
    try:
        with engine.begin() as connection:
            counts = reconcile_tombstones(connection, user_ids)
    except SQLAlchemyError as exc:
        raise RestoreFailed("could not reconcile erasure tombstones on restored database") from exc
    finally:
        engine.dispose()
    return len(user_ids), sum(counts.values())


def assert_restored_database_clean(connection: Connection, settings: Settings) -> int:
    user_ids = erasure_user_ids(settings)
    if not user_ids:
        return 0
    counts = tombstoned_row_counts(connection, user_ids)
    if sum(counts.values()):
        raise RestoreFailed("restored database still contains tombstoned erased rows")
    return len(user_ids)
