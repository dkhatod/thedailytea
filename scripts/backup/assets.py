"""Snapshot and verify the pinned font, licence and font-CSS bytes for backups."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from app.services.artifact_contract import ShippedAssets
from scripts.backup.manifest import (
    AssetChecksumMismatch,
    AssetMissing,
    BackupAsset,
    BackupManifest,
    BackupRefused,
    ManifestInvalid,
    file_sha256,
    safe_plain_name,
    safe_relative_path,
)


def pinned_asset_sources(repo_root: Path) -> tuple[tuple[str, Path], ...]:
    found: dict[str, Path] = {}
    shipped = ShippedAssets(root=repo_root)
    globs = (
        (shipped.fonts_dir, "*.woff2"),
        (shipped.fonts_dir, "*.txt"),
        (shipped.legacy_licence_dir, "*.txt"),
        (shipped.font_css.parent, shipped.font_css.name),
    )
    for directory, pattern in globs:
        for path in sorted(directory.glob(pattern)):
            if not path.is_file():
                continue
            relative = path.relative_to(repo_root).as_posix()
            if path.stat().st_size <= 0:
                raise AssetMissing(f"pinned asset is empty: {relative}")
            found[relative] = path
    if not found:
        raise AssetMissing("pinned backup assets are missing")
    return tuple((relative, found[relative]) for relative in sorted(found))


def snapshot_assets(repo_root: Path, backup_root: Path, asset_dir: str) -> tuple[BackupAsset, ...]:
    plain = safe_plain_name(asset_dir)
    if plain is None:
        raise BackupRefused("backup asset directory name is invalid")
    destination_root = backup_root / plain
    destination_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    destination_root.chmod(0o700)
    records: list[BackupAsset] = []
    for relative, source in pinned_asset_sources(repo_root):
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        destination = destination_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination.write_bytes(data)
        destination.chmod(0o600)
        if file_sha256(destination) != digest or destination.stat().st_size != len(data):
            raise AssetChecksumMismatch(f"pinned asset copy failed checksum: {relative}")
        records.append(BackupAsset(path=relative, sha256=digest, bytes=len(data)))
    return tuple(records)


def asset_dir_path(backup_root: Path, manifest: BackupManifest) -> Path:
    if manifest.asset_dir is None:
        raise ManifestInvalid("backup manifest asset_dir is missing")
    plain = safe_plain_name(manifest.asset_dir)
    if plain is None:
        raise ManifestInvalid("backup manifest asset_dir is invalid")
    return backup_root / plain


def verify_assets_on_disk(root: Path | None, manifest: BackupManifest) -> dict[str, BackupAsset]:
    if not manifest.assets:
        return {}
    if root is None:
        raise AssetMissing("backup asset directory is missing")
    verified: dict[str, BackupAsset] = {}
    for record in manifest.assets:
        relative = safe_relative_path(record.path)
        if relative is None:
            raise ManifestInvalid("backup manifest asset path is invalid")
        path = root / relative
        if not path.is_file():
            raise AssetMissing(f"backup asset is missing: {relative}")
        if path.stat().st_size != record.bytes:
            raise AssetChecksumMismatch(
                f"backup asset size does not match its manifest: {relative}"
            )
        if file_sha256(path) != record.sha256:
            raise AssetChecksumMismatch(
                f"backup asset checksum does not match its manifest: {relative}"
            )
        verified[relative] = record
    return verified


def materialize_assets(
    backup_root: Path,
    manifest: BackupManifest,
    target: Path,
) -> dict[str, BackupAsset]:
    source_root = asset_dir_path(backup_root, manifest)
    records = verify_assets_on_disk(source_root, manifest)
    if target.exists():
        if not target.is_dir() or any(target.iterdir()):
            raise BackupRefused("asset restore target must be an empty directory")
    else:
        target.mkdir(parents=True, mode=0o700)
    target.chmod(0o700)
    for relative, record in records.items():
        source = source_root / relative
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != record.sha256 or len(data) != record.bytes:
            raise AssetChecksumMismatch(f"backup asset changed while restoring: {relative}")
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination.write_bytes(data)
        destination.chmod(0o600)
        if file_sha256(destination) != record.sha256:
            raise AssetChecksumMismatch(f"restored asset copy failed checksum: {relative}")
    return records


def asset_records_by_path(manifest: BackupManifest) -> dict[str, BackupAsset]:
    return {record.path: record for record in manifest.assets}


def assets_by_basename(assets: Mapping[str, BackupAsset]) -> dict[str, tuple[BackupAsset, ...]]:
    grouped: dict[str, list[BackupAsset]] = {}
    for record in assets.values():
        grouped.setdefault(record.path.rsplit("/", 1)[-1], []).append(record)
    return {name: tuple(rows) for name, rows in grouped.items()}
