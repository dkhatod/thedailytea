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
        default=14,
        ge=1,
        le=3650,
        description="Days a backup manifest stays unexpired; recorded as expires_at.",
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

    @field_validator("db_backup_dir", mode="before")
    @classmethod
    def _local_filesystem_path(cls, value: Any) -> Path:
        raw = str(value).strip()
        if not raw or "://" in raw:
            raise ValueError("DB_BACKUP_DIR must be a local filesystem path, not a URL")
        return Path(raw)

    @field_validator("db_backup_pg_dump", "db_backup_pg_restore")
    @classmethod
    def _tool_name_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("backup tool path must not be blank")
        return cleaned
