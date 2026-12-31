"""Backup manifest shape, errors and checksums for local backup drills."""

from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.db_targets import DatabaseIdentity

MANIFEST_VERSION = 1
MANIFEST_FORMAT = "pg_dump_custom"
KEY_FINGERPRINT_MESSAGE = b"thedailytea.backup.secrets-key-fingerprint.v1"
CHECKSUM_RE = re.compile(r"^[0-9a-f]{64}$")


class BackupRefused(RuntimeError):
    """A backup, verification or restore drill was refused safely."""


class BackupDisabled(BackupRefused):
    """Local backup writing is switched off in settings."""


class ManifestInvalid(BackupRefused):
    """The manifest is missing, unreadable, malformed or names a bad file."""


class ChecksumMismatch(BackupRefused):
    """The dump bytes do not match the manifest checksum."""


class AssetMissing(BackupRefused):
    """A pinned asset named by the backup manifest is absent."""


class AssetChecksumMismatch(ChecksumMismatch):
    """A pinned asset does not match its manifest digest or size."""


class WrongSecretsKey(BackupRefused):
    """The current SECRETS_KEY does not match the one the backup was bound to."""


class CodeShaMismatch(BackupRefused):
    """The manifest was bound to a different code SHA."""


class ToolFailed(BackupRefused):
    """pg_dump or pg_restore failed; raw stderr is suppressed."""


class RestoreFailed(BackupRefused):
    """The restored scratch database did not match the manifest."""


class EditionReopenFailed(RestoreFailed):
    """A restored owned edition could not be reopened from its stored artifacts."""


class ExpiredBackup(BackupRefused):
    """The backup manifest retention expiry has passed."""


class ResidualErasedData(BackupRefused):
    """The live database still holds rows for an erased tombstoned account."""


def parse_utc_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not re.match(
        r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", value
    ):
        raise ManifestInvalid("backup manifest timestamp is invalid")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError as exc:
        raise ManifestInvalid("backup manifest timestamp is invalid") from exc


@dataclass(frozen=True)
class BackupAsset:
    path: str
    sha256: str
    bytes: int

    def to_dict(self) -> dict[str, Any]:
        return {"path": self.path, "sha256": self.sha256, "bytes": self.bytes}


def safe_relative_path(value: Any) -> str | None:
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return value


def safe_plain_name(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    if Path(value).name != value or value in (".", ".."):
        return None
    return value


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def secrets_key_fingerprint(secrets_key: str) -> str:
    return hmac.new(
        secrets_key.encode("utf-8"), KEY_FINGERPRINT_MESSAGE, hashlib.sha256
    ).hexdigest()


def _parse_assets(raw: Any) -> tuple[BackupAsset, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ManifestInvalid("backup manifest assets must be a list")
    assets: list[BackupAsset] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ManifestInvalid("backup manifest asset must be an object")
        path = safe_relative_path(item.get("path"))
        if path is None:
            raise ManifestInvalid("backup manifest asset path is invalid")
        if path in seen:
            raise ManifestInvalid("backup manifest asset paths must be unique")
        seen.add(path)
        sha = item.get("sha256")
        if not isinstance(sha, str) or not CHECKSUM_RE.match(sha):
            raise ManifestInvalid("backup manifest asset sha256 is not a SHA-256 hex digest")
        size = item.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ManifestInvalid("backup manifest asset bytes is invalid")
        assets.append(BackupAsset(path=path, sha256=sha, bytes=size))
    return tuple(assets)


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
    asset_dir: str | None = None
    assets: tuple[BackupAsset, ...] = ()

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
            "asset_dir": self.asset_dir,
            "assets": [asset.to_dict() for asset in self.assets],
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
        created_at = parse_utc_timestamp(str(raw["created_at"]))
        expires_at = parse_utc_timestamp(str(raw["expires_at"]))
        if expires_at < created_at:
            raise ManifestInvalid("backup manifest expiry precedes its creation")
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
        assets = _parse_assets(raw.get("assets"))
        raw_asset_dir = raw.get("asset_dir")
        asset_dir = safe_plain_name(raw_asset_dir) if raw_asset_dir is not None else None
        if raw_asset_dir is not None and asset_dir is None:
            raise ManifestInvalid("backup manifest asset_dir must be a plain directory name")
        if assets and asset_dir is None:
            raise ManifestInvalid("backup manifest asset_dir is missing")
        if not assets and asset_dir is not None:
            raise ManifestInvalid("backup manifest asset_dir has no assets")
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
            asset_dir=asset_dir,
            assets=assets,
        )
