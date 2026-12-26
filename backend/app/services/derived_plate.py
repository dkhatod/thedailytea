"""The derived plate store: content-digest key, verified sidecar, disposable files.

The implementation behind `services/derived_pictures.py`'s public names.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TRANSFORMS = ("enlarge-v3",)

DEFAULT_ROOT = ".cache/derived-pictures"

_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def root_from_env() -> Path:
    """The store the process writes and reads: one directory, configurable, disposable."""
    return Path(os.environ.get("DERIVED_PICTURE_DIR") or DEFAULT_ROOT).expanduser()


def key_for(source_digest: str, transform: str) -> str:
    """The key of one plate: the source content digest and the transform that made it."""
    if transform not in TRANSFORMS:
        raise ValueError(f"unknown transform: {transform}")
    if not isinstance(source_digest, str) or not _DIGEST.match(source_digest):
        raise ValueError("a plate needs the source content digest it came from")
    return hashlib.sha256(f"{transform}\n{source_digest}".encode()).hexdigest()


@dataclass(frozen=True)
class Plate:
    """One verified derived plate: its bytes, its sidecar fact and its identity."""

    source_digest: str
    transform: str
    artifact_digest: str
    body: bytes
    fact: dict[str, Any]
    path: Path


def _write_atomic(target: Path, payload: bytes) -> None:
    partial = target.with_name(f".{target.name}.{os.getpid()}.part")
    try:
        partial.write_bytes(payload)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


@dataclass(frozen=True)
class Store:
    """A directory of derived plates, keyed by source digest and transform, with no database."""

    root: Path

    @classmethod
    def at(cls, root: str | os.PathLike[str] | None = None) -> Store:
        directory = Path(root).expanduser() if root is not None else root_from_env()
        directory.mkdir(parents=True, exist_ok=True)
        return cls(root=directory)

    def path(self, source_digest: str, transform: str) -> Path:
        key = key_for(source_digest, transform)
        if not _DIGEST.match(key):  # pragma: no cover - sha256 is always hex
            raise ValueError("bad key")
        return self.root / f"{key}.png"

    def sidecar(self, source_digest: str, transform: str) -> Path:
        return self.path(source_digest, transform).with_suffix(".json")

    def record(self, source_digest: str, transform: str) -> Plate | None:
        """The plate and its verified sidecar, or `None` when missing, corrupt or mismatched."""
        plate_path = self.path(source_digest, transform)
        try:
            body = plate_path.read_bytes()
            recorded = json.loads(self.sidecar(source_digest, transform).read_text())
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(recorded, dict):
            return None
        artifact = hashlib.sha256(body).hexdigest()
        if (
            recorded.get("transform") != transform
            or recorded.get("source_digest") != source_digest
            or recorded.get("artifact_digest") != artifact
        ):
            return None
        return Plate(
            source_digest=source_digest,
            transform=transform,
            artifact_digest=artifact,
            body=body,
            fact=recorded,
            path=plate_path,
        )

    def read(self, source_digest: str, transform: str) -> bytes | None:
        """The stored plate's bytes, or `None`: a cold store is not an error."""
        plate = self.record(source_digest, transform)
        return plate.body if plate is not None else None

    def store(
        self,
        source_digest: str,
        transform: str,
        body: bytes,
        *,
        fact: dict[str, Any] | None = None,
        replace: bool = False,
    ) -> Plate:
        """Write one plate and its sidecar; refuse to replace one this run did not write."""
        target = self.path(source_digest, transform)
        if target.is_file() and not replace:
            raise FileExistsError(f"{target.name} exists; pass replace to measure it again")
        artifact = hashlib.sha256(body).hexdigest()
        recorded = dict(fact or {})
        recorded.update(
            {"transform": transform, "source_digest": source_digest, "artifact_digest": artifact}
        )
        _write_atomic(target, body)
        _write_atomic(self.sidecar(source_digest, transform), json.dumps(recorded).encode())
        return Plate(
            source_digest=source_digest,
            transform=transform,
            artifact_digest=artifact,
            body=body,
            fact=recorded,
            path=target,
        )


__all__ = [
    "DEFAULT_ROOT",
    "TRANSFORMS",
    "Plate",
    "Store",
    "key_for",
    "root_from_env",
]
