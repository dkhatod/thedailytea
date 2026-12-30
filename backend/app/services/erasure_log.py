"""Durable account-erasure tombstone log kept outside backup bundles."""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.services.clock import resolve_now

TOMBSTONE_VERSION = 1
TOMBSTONE_KINDS = frozenset({"account"})
TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


class ErasureRefused(RuntimeError):
    """An erasure tombstone log path or operation was refused."""


class TombstoneLogInvalid(ErasureRefused):
    """The erasure tombstone log is unreadable or malformed."""


@dataclass(frozen=True)
class TombstoneEntry:
    user_id: str
    erased_at: str
    kind: str = "account"

    def to_dict(self) -> dict[str, str | int]:
        return {
            "version": TOMBSTONE_VERSION,
            "kind": self.kind,
            "user_id": self.user_id,
            "erased_at": self.erased_at,
        }


def _utc_iso(value: datetime | None) -> str:
    moment = resolve_now(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_uuid(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TombstoneLogInvalid("erasure tombstone user_id is invalid")
    try:
        return str(uuid.UUID(value.strip()))
    except ValueError as exc:
        raise TombstoneLogInvalid("erasure tombstone user_id is invalid") from exc


def _parse_timestamp(value: object) -> str:
    if not isinstance(value, str) or not TIMESTAMP_RE.match(value):
        raise TombstoneLogInvalid("erasure tombstone erased_at is invalid")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise TombstoneLogInvalid("erasure tombstone erased_at is invalid") from exc
    return value


def validate_tombstone_path(path: Path, *, backup_dir: Path | None = None) -> Path:
    raw = str(path).strip()
    lowered = raw.lower()
    if not raw or "://" in raw or lowered.startswith(("http:", "https:", "file:", "s3:")):
        raise ErasureRefused("erasure tombstone log must be a local filesystem path")
    candidate = Path(path)
    if backup_dir is not None:
        root = Path(backup_dir).resolve(strict=False)
        target = candidate.resolve(strict=False)
        if target == root or root in target.parents:
            raise ErasureRefused("erasure tombstone log must live outside the backup directory")
    return candidate


def read_tombstones(path: Path) -> tuple[TombstoneEntry, ...]:
    if not path.exists():
        return ()
    if not path.is_file():
        raise TombstoneLogInvalid("erasure tombstone log is not a file")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise TombstoneLogInvalid("erasure tombstone log is unreadable") from exc
    entries: list[TombstoneEntry] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TombstoneLogInvalid("erasure tombstone log line is not valid JSON") from exc
        if not isinstance(raw, dict):
            raise TombstoneLogInvalid("erasure tombstone log entry must be an object")
        if raw.get("version") != TOMBSTONE_VERSION:
            raise TombstoneLogInvalid("erasure tombstone log version is unsupported")
        kind = raw.get("kind")
        if not isinstance(kind, str) or kind not in TOMBSTONE_KINDS:
            raise TombstoneLogInvalid("erasure tombstone kind is unsupported")
        entries.append(
            TombstoneEntry(
                user_id=_parse_uuid(raw.get("user_id")),
                erased_at=_parse_timestamp(raw.get("erased_at")),
                kind=kind,
            )
        )
    return tuple(entries)


def tombstoned_user_ids(path: Path) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for entry in read_tombstones(path):
        seen.setdefault(entry.user_id, None)
    return tuple(seen)


def record_tombstone(
    path: Path,
    *,
    user_id: uuid.UUID | str,
    backup_dir: Path | None = None,
    now: datetime | None = None,
    kind: str = "account",
) -> TombstoneEntry:
    target = validate_tombstone_path(path, backup_dir=backup_dir)
    if kind not in TOMBSTONE_KINDS:
        raise ErasureRefused("erasure tombstone kind is unsupported")
    canonical = _parse_uuid(str(user_id))
    for existing in read_tombstones(target):
        if existing.kind == kind and existing.user_id == canonical:
            return existing
    entry = TombstoneEntry(user_id=canonical, erased_at=_utc_iso(now), kind=kind)
    parent = target.parent
    parent_existed = parent.exists()
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not parent_existed:
        parent.chmod(0o700)
    line = json.dumps(entry.to_dict(), sort_keys=True) + "\n"
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, line.encode("utf-8"))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    target.chmod(0o600)
    dir_fd = os.open(parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)
    return entry
