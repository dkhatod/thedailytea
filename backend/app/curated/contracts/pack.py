"""The style/desk pack contract: one manifest, additive style rows and a frozen digest.

A pack is a folder under `backend/app/curated/packs/<id>/` with `pack.json` and the style
fragments it adds. The style loader owns merging and validation; this module owns the
manifest shape, the pack digest and the identity a published edition freezes.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import Field, field_validator

from .common import CuratedModel

PACK_ID_PATTERN = r"^[a-z][a-z0-9_]{0,31}$"
SEMVER_PATTERN = r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
DEFAULT_CHECKS = (
    "schema",
    "owner",
    "capabilities",
    "assets",
    "docs",
    "preview",
    "example_drift",
    "core_names",
    "hand_mirrors",
)


class PackError(ValueError):
    """A pack row or manifest the loader cannot honour, with a code and a fix."""

    def __init__(self, code: str, message: str, fix: str) -> None:
        self.code = code
        self.message = message
        self.fix = fix
        super().__init__(f"{code}: {message} Fix: {fix}")


class PackCutout(CuratedModel):
    """The source picture a supplied alpha is aligned to, and its same-frame pixels."""

    source_digest: str = Field(pattern=SHA256_PATTERN)
    frame_px: tuple[Annotated[int, Field(ge=1)], Annotated[int, Field(ge=1)]]
    kind: Literal["portrait", "object", "general"] = "general"
    alignment: Literal["same_frame"] = "same_frame"


class PackAsset(CuratedModel):
    """One file a pack ships, pinned by its SHA-256 and its licence when it is a face or cut-out."""

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)
    licence: str = ""
    cutout: PackCutout | None = None

    @field_validator("path")
    @classmethod
    def _inside_the_pack(cls, value: str) -> str:
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"asset path {value!r} leaves the pack folder")
        return value


class PackIdentity(CuratedModel):
    """What a frozen edition records about the pack its style came from."""

    id: str = Field(pattern=PACK_ID_PATTERN)
    version: str = Field(pattern=SEMVER_PATTERN)
    schema_version: str = Field(min_length=1)
    digest: str = Field(pattern=SHA256_PATTERN)


class PackManifest(CuratedModel):
    """The one manifest every pack folder declares; no central pack registry."""

    id: str = Field(pattern=PACK_ID_PATTERN)
    version: str = Field(pattern=SEMVER_PATTERN)
    schema_version: str = Field(min_length=1)
    kind: Literal["style", "desk", "section"]
    owner: str = Field(min_length=1)
    description: str = Field(min_length=1)
    base_style: str = Field(default="magazine", pattern=PACK_ID_PATTERN)
    rows: tuple[str, ...] = Field(min_length=1)
    provides: tuple[str, ...] = Field(min_length=1)
    requires: tuple[str, ...] = ()
    assets: tuple[PackAsset, ...] = ()
    fonts: tuple[str, ...] = ()
    licences: tuple[str, ...] = ()
    docs: str = Field(default="README.md", min_length=1)
    preview: str = Field(default="preview.json", min_length=1)
    checks: tuple[str, ...] = DEFAULT_CHECKS


def pack_digest(manifest: PackManifest, rows: Mapping[str, bytes]) -> str:
    """The pack's content digest: manifest and row bytes, in declared row order."""
    digest = hashlib.sha256()
    digest.update(manifest.model_dump_json().encode("utf-8"))
    digest.update(b"\0")
    for name in manifest.rows:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(rows[name])
        digest.update(b"\0")
    return digest.hexdigest()


def pack_identity(manifest: PackManifest, rows: Mapping[str, bytes]) -> PackIdentity:
    """The identity a Style carries and a published edition freezes."""
    return PackIdentity(
        id=manifest.id,
        version=manifest.version,
        schema_version=manifest.schema_version,
        digest=pack_digest(manifest, rows),
    )
