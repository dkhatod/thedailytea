"""Backup expiry checks and rotation of expired local backup bundles."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from scripts.backup.manifest import (
    BackupManifest,
    ExpiredBackup,
    ManifestInvalid,
    safe_plain_name,
)


def utc_now(now: datetime | None = None) -> datetime:
    moment = datetime.now(UTC) if now is None else now
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def manifest_expires_at(manifest: BackupManifest) -> datetime:
    from scripts.backup.manifest import parse_utc_timestamp

    return parse_utc_timestamp(manifest.expires_at)


def manifest_expired(manifest: BackupManifest, *, now: datetime | None = None) -> bool:
    return utc_now(now) >= manifest_expires_at(manifest)


def ensure_unexpired(manifest: BackupManifest, *, now: datetime | None = None) -> None:
    if manifest_expired(manifest, now=now):
        raise ExpiredBackup(
            f"backup expired at {manifest.expires_at}; rotation removes expired bundles"
        )


def _read_manifest_file(path: Path) -> BackupManifest:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestInvalid("backup manifest is not valid JSON") from exc
    return BackupManifest.from_dict(raw)


def _remove_bundle(backup_root: Path, manifest_path: Path, manifest: BackupManifest) -> None:
    dump_path = backup_root / manifest.dump_file
    if dump_path.is_file() or dump_path.is_symlink():
        dump_path.unlink(missing_ok=True)
    if manifest.asset_dir is not None:
        plain = safe_plain_name(manifest.asset_dir)
        if plain is None:
            raise ManifestInvalid("backup manifest asset_dir must be a plain directory name")
        asset_root = backup_root / plain
        if asset_root.exists():
            shutil.rmtree(asset_root)
    manifest_path.unlink(missing_ok=True)


def prune_expired_backups(
    backup_root: Path,
    *,
    now: datetime | None = None,
    keep: Callable[[BackupManifest], bool] | None = None,
) -> tuple[str, ...]:
    root = Path(backup_root)
    if not root.is_dir():
        return ()
    moment = utc_now(now)
    removed: list[str] = []
    for manifest_path in sorted(root.glob("*.manifest.json")):
        manifest = _read_manifest_file(manifest_path)
        if not manifest_expired(manifest, now=moment):
            continue
        if keep is not None and keep(manifest):
            continue
        _remove_bundle(root, manifest_path, manifest)
        removed.append(manifest_path.name.removesuffix(".manifest.json"))
    return tuple(removed)
