"""Local PostgreSQL backup settings (Stage 2 B5).

Backups are local files written only when an operator runs the backup command.
No field names a remote destination: nothing uploads automatically. The
binary paths are configurable for installs where pg_dump/pg_restore are not on
PATH. Field names map to upper-case environment variables (DB_BACKUP_DIR, ...).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

DEFAULT_BACKUP_RETENTION_DAYS = 30


class BackupConfig(BaseModel):
    """Where local dumps go, how long they are retained and which tools run."""

    db_backup_enabled: bool = Field(
        default=True,
        description=(
            "Allow the explicit backup command to write local dumps. False refuses "
            "new backups; verify and restore still work."
        ),
    )
    db_backup_dir: Path = Field(
        default=Path("data/backups"),
        description=(
            "Private local directory for pg_dump custom-format dumps and their "
            "JSON manifests. Must be a filesystem path, never a remote URL."
        ),
    )
    db_backup_retention_days: int = Field(
        default=DEFAULT_BACKUP_RETENTION_DAYS,
        ge=1,
        le=3650,
        description=(
            "Disclosed days a backup stays restorable after erase; recorded as manifest "
            "expires_at and expired bundles are refused and rotated out."
        ),
    )
    db_erasure_tombstone_file: Path = Field(
        default=Path("data/erasure-tombstones.jsonl"),
        description=(
            "Durable account erase tombstone log kept outside DB_BACKUP_DIR. "
            "Any restore re-applies its deletions before serving."
        ),
    )
    db_backup_pg_dump: str = Field(
        default="pg_dump",
        min_length=1,
        description="pg_dump executable used for custom-format local backups.",
    )
    db_backup_pg_restore: str = Field(
        default="pg_restore",
        min_length=1,
        description="pg_restore executable used for verify and restore drills.",
    )
    db_backup_verify_after_dump: bool = Field(
        default=True,
        description="Run manifest, checksum, key and archive-list verification after each dump.",
    )

    @field_validator("db_backup_dir", "db_erasure_tombstone_file", mode="before")
    @classmethod
    def _local_filesystem_path(cls, value: Any) -> Path:
        raw = str(value).strip()
        if not raw or "://" in raw:
            raise ValueError("backup paths must be local filesystem paths, not URLs")
        return Path(raw)

    @field_validator("db_backup_pg_dump", "db_backup_pg_restore")
    @classmethod
    def _tool_name_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("backup tool path must not be blank")
        return cleaned
