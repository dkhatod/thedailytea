"""The frozen-edition artifact_manifest v1 contract: shape, descriptors, digest.

This module owns the vocabulary and validation; `artifact_manifest.py` builds and
`artifact_verify.py` checks stored bytes without importing the builder.
"""

from __future__ import annotations

import re
import uuid
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import TypeGuard

from app.curated.contracts.canonical import json_digest as json_digest
from app.curated.contracts.canonical import sha256_digest
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.engine_versions import (
    PLAN_SCHEMA_VERSION as PLAN_SCHEMA_VERSION,
)
from app.curated.contracts.engine_versions import (
    RENDERER_VERSION as RENDERER_VERSION,
)
from app.services.jcs import CanonicalizationError, jcs_bytes

MANIFEST_VERSION = 1
CURRENT_SCHEMA = int(SCHEMA_VERSION)
SUPPORTED_PLAN_SCHEMAS = frozenset(range(CURRENT_SCHEMA - 2, CURRENT_SCHEMA + 1))
SUPPORTED_RENDERERS = frozenset(f"page-plan/{number}" for number in SUPPORTED_PLAN_SCHEMAS)
RETENTION_MODES = frozenset({"smart_clean", "permanent"})
RETENTION_POLICY_VERSION = 1
RETENTION_ROOT_KEYS = (
    "edition",
    "contracts",
    "retention",
    "snapshots",
    "parts",
    "style_assets",
    "fonts",
    "assets",
    "inclusions",
)

PLAN_MEDIA_TYPE = "application/vnd.thedailytea.page-plan+json"
WIRE_MEDIA_TYPE = "application/vnd.thedailytea.plan-wire+gzip"
FONT_MEDIA_TYPE = "font/woff2"
FONT_CSS_MEDIA_TYPE = "text/css; charset=utf-8"
LICENCE_MEDIA_TYPE = "text/plain; charset=utf-8"
FONT_CSS_ASSET_ID = "frontend/src/lib/curated/curated-fonts.css"
ROOT = Path(__file__).resolve().parents[3]
_VALIDATION_CACHE_LIMIT = 16
_VALIDATION_CACHE: OrderedDict[str, dict[str, object]] = OrderedDict()
_VALIDATION_CACHE_LOCK = Lock()


@dataclass(frozen=True)
class ShippedAssets:
    root: Path

    @property
    def fonts_dir(self) -> Path:
        return self.root / "frontend" / "static" / "fonts" / "curated"

    @property
    def legacy_licence_dir(self) -> Path:
        return self.root / "frontend" / "static" / "fonts" / "licenses"

    @property
    def licence_dirs(self) -> tuple[Path, ...]:
        return (self.fonts_dir, self.legacy_licence_dir)

    @property
    def font_css(self) -> Path:
        return self.root / FONT_CSS_ASSET_ID

    @property
    def pins(self) -> Path:
        return self.fonts_dir / "shipped-assets-pins.json"

    def font_path(self, file_name: str) -> Path:
        return self.fonts_dir / Path(file_name).name

    def licence_by_name(self, name: str) -> Path | None:
        safe = Path(name).name
        if safe != name:
            return None
        for directory in self.licence_dirs:
            path = directory / safe
            if path.is_file():
                return path
        return None

    def licence_path(self, typeface: str) -> tuple[Path, str]:
        slug = typeface.lower()
        candidates = (
            f"OFL-{slug}.txt",
            f"OFL-{slug.replace(' ', '')}.txt",
            f"OFL-{slug.replace(' ', '-')}.txt",
        )
        for name in candidates:
            path = self.licence_by_name(name)
            if path is not None:
                return path, name
        raise ArtifactMissing("missing_licence", {"asset": typeface})


SHIPPED_ASSETS = ShippedAssets(ROOT)


def shipped_assets() -> ShippedAssets:
    return SHIPPED_ASSETS


DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
SAFE_INTEGER = 2**53 - 1
TRIGGERS = frozenset({"schedule", "manual", "catchup"})
ROLES = frozenset({"plan", "wire"})


class ManifestInvalid(ValueError):
    """The manifest fails its v1 shape or digest contract."""

    code = "manifest_invalid"
    category = "dependency"
    retryable = False

    def __init__(self, failure: str, params: Mapping[str, object] | None = None) -> None:
        self.failure = failure
        self.params = dict(params or {})
        super().__init__(f"manifest invalid: {failure}")

    @property
    def reason(self) -> dict[str, object]:
        return {
            "kind": "publication",
            "code": self.code,
            "params": {"failure": self.failure, **self.params},
        }


class ArtifactMissing(ValueError):
    """A required shipped or pinned artifact is absent or does not match."""

    code = "artifact_missing"
    category = "dependency"
    retryable = False

    def __init__(self, failure: str, params: Mapping[str, object] | None = None) -> None:
        self.failure = failure
        self.params = dict(params or {})
        super().__init__(f"artifact missing: {failure}")

    @property
    def reason(self) -> dict[str, object]:
        return {
            "kind": "publication",
            "code": self.code,
            "params": {"failure": self.failure, **self.params},
        }


class ArtifactUnavailable(ValueError):
    """An owned stored artifact is missing or corrupt on reopen."""

    code = "edition_artifact_unavailable"
    category = "dependency"
    retryable = False

    def __init__(self, failure: str, params: Mapping[str, object] | None = None) -> None:
        self.failure = failure
        self.params = dict(params or {})
        super().__init__(f"artifact unavailable: {failure}")

    @property
    def reason(self) -> dict[str, object]:
        return {
            "kind": "publication",
            "code": self.code,
            "params": {"failure": self.failure, **self.params},
        }


class RendererUnsupported(ValueError):
    """The stored renderer or plan contract is not installed."""

    code = "edition_renderer_unavailable"
    category = "dependency"
    retryable = False

    def __init__(self, renderer_version: str, plan_schema_version: object) -> None:
        self.renderer_version = renderer_version
        self.plan_schema_version = plan_schema_version
        self.reason = {
            "kind": "publication",
            "code": self.code,
            "params": {"renderer_version": renderer_version},
        }
        super().__init__("renderer unsupported")


def renderer_supported(renderer_version: object, plan_schema_version: object) -> bool:
    return (
        isinstance(renderer_version, str)
        and isinstance(plan_schema_version, int)
        and not isinstance(plan_schema_version, bool)
        and plan_schema_version in SUPPORTED_PLAN_SCHEMAS
        and renderer_version in SUPPORTED_RENDERERS
        and renderer_version == f"page-plan/{plan_schema_version}"
    )


def ensure_renderer_supported(renderer_version: object, plan_schema_version: object) -> None:
    if not renderer_supported(renderer_version, plan_schema_version):
        raise RendererUnsupported(
            renderer_version if isinstance(renderer_version, str) else "",
            plan_schema_version,
        )


def compute_manifest_digest(manifest: Mapping[str, object]) -> str:
    body = {key: value for key, value in manifest.items() if key != "manifest_digest"}
    try:
        encoded = jcs_bytes(body, reject_floats=True)
    except CanonicalizationError as error:
        raise ManifestInvalid("unserializable", {"detail": str(error)}) from error
    return sha256_digest(encoded)


def _is_digest(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and DIGEST_PATTERN.fullmatch(value) is not None


def _is_safe_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and abs(value) <= SAFE_INTEGER


def _is_text(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value)


def _require(mapping: Mapping[str, object], key: str, failure: str) -> object:
    if key not in mapping:
        raise ManifestInvalid("missing_field", {"field": key, "failure": failure})
    return mapping[key]


def _check_no_floats(value: object, path: str, failure: str) -> None:
    if isinstance(value, float):
        raise ManifestInvalid("float", {"path": path, "failure": failure})
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > SAFE_INTEGER:
            raise ManifestInvalid("unsafe_integer", {"path": path, "failure": failure})
        return
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ManifestInvalid("non_string_key", {"path": path, "failure": failure})
            _check_no_floats(child, f"{path}.{key}", failure)
        return
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, child in enumerate(value):
            _check_no_floats(child, f"{path}[{index}]", failure)
        return
    if value is None or isinstance(value, (str, bool)):
        return
    raise ManifestInvalid("unsupported_type", {"path": path, "failure": failure})


def _check_annotations(value: object, path: str) -> None:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("annotations_invalid", {"path": path})
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, str):
            raise ManifestInvalid("annotations_invalid", {"path": path})


def _check_descriptor(
    value: object, path: str, *, media_type: str | None = None
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("descriptor_invalid", {"path": path})
    if not _is_text(value.get("mediaType")):
        raise ManifestInvalid("descriptor_media_type", {"path": path})
    if media_type is not None and value.get("mediaType") != media_type:
        raise ManifestInvalid("descriptor_media_type", {"path": path})
    if not _is_digest(value.get("digest")):
        raise ManifestInvalid("bad_digest", {"path": path})
    size = value.get("size")
    if not _is_safe_int(size) or size < 0:
        raise ManifestInvalid("descriptor_size", {"path": path})
    annotations = value.get("annotations")
    if annotations is not None:
        _check_annotations(annotations, f"{path}.annotations")
    return value


def _uuid_text(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def _validate_edition(value: object) -> None:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("edition_invalid", {})
    for key in ("id", "paper_id"):
        if not _uuid_text(_require(value, key, "edition")):
            raise ManifestInvalid("edition_invalid", {"field": key})
    number = _require(value, "number", "edition")
    if not _is_safe_int(number) or number < 1:
        raise ManifestInvalid("edition_invalid", {"field": "number"})
    for key in ("local_date", "composed_at"):
        if not _is_text(_require(value, key, "edition")):
            raise ManifestInvalid("edition_invalid", {"field": key})
    if _require(value, "trigger", "edition") not in TRIGGERS:
        raise ManifestInvalid("edition_invalid", {"field": "trigger"})
    slot = value.get("scheduled_slot")
    if slot is not None and not _is_text(slot):
        raise ManifestInvalid("edition_invalid", {"field": "scheduled_slot"})


def _validate_contracts(value: object) -> None:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("contracts_invalid", {})
    schema = _require(value, "plan_schema_version", "contracts")
    if not _is_safe_int(schema) or schema < 1:
        raise ManifestInvalid("contracts_invalid", {"field": "plan_schema_version"})
    for key in ("composition_version", "renderer_version"):
        if not _is_text(_require(value, key, "contracts")):
            raise ManifestInvalid("contracts_invalid", {"field": key})


def _validate_retention(value: object) -> str:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("retention_invalid", {})
    mode = _require(value, "mode", "retention")
    if mode not in RETENTION_MODES:
        raise ManifestInvalid("retention_invalid", {"field": "mode"})
    policy = _require(value, "policy_version", "retention")
    if not _is_safe_int(policy) or policy < 1:
        raise ManifestInvalid("retention_invalid", {"field": "policy_version"})
    if not _is_text(_require(value, "decided_at", "retention")):
        raise ManifestInvalid("retention_invalid", {"field": "decided_at"})
    return str(mode)


def _validate_snapshots(value: object) -> None:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("snapshots_invalid", {})
    for key in ("frozen_layout_sha256", "frozen_sources_sha256"):
        if not _is_digest(_require(value, key, "snapshots")):
            raise ManifestInvalid("snapshots_invalid", {"field": key})


def _part_key(part: Mapping[str, object]) -> tuple[str, str, int]:
    page_n = part.get("page_n")
    return (
        str(part.get("role")),
        str(part.get("frame")),
        page_n if isinstance(page_n, int) else -1,
    )


def _validate_parts(value: object) -> None:
    if not isinstance(value, list):
        raise ManifestInvalid("parts_invalid", {})
    seen: set[tuple[str, str, int]] = set()
    keys: list[tuple[str, str, int]] = []
    for index, raw in enumerate(value):
        part = _check_descriptor(raw, f"parts[{index}]")
        role = part.get("role")
        if role not in ROLES:
            raise ManifestInvalid("parts_invalid", {"field": "role"})
        media = PLAN_MEDIA_TYPE if role == "plan" else WIRE_MEDIA_TYPE
        if part.get("mediaType") != media:
            raise ManifestInvalid("descriptor_media_type", {"path": f"parts[{index}]"})
        if not _is_text(part.get("frame")):
            raise ManifestInvalid("parts_invalid", {"field": "frame"})
        if role == "wire":
            page_n = part.get("page_n")
            if not _is_safe_int(page_n) or page_n < 0:
                raise ManifestInvalid("parts_invalid", {"field": "page_n"})
        elif part.get("page_n") is not None:
            raise ManifestInvalid("parts_invalid", {"field": "page_n"})
        key = _part_key(part)
        if key in seen:
            raise ManifestInvalid("duplicate_descriptor", {"path": f"parts[{index}]"})
        seen.add(key)
        keys.append(key)
    if keys != sorted(keys):
        raise ManifestInvalid("parts_unsorted", {})


def _validate_style_assets(value: object) -> None:
    if not isinstance(value, list):
        raise ManifestInvalid("style_assets_invalid", {})
    seen: set[str] = set()
    roles: set[str] = set()
    for index, raw in enumerate(value):
        item = _check_descriptor(raw, f"style_assets[{index}]")
        role = item.get("role")
        if not _is_text(role):
            raise ManifestInvalid("style_assets_invalid", {"field": "role"})
        if role in seen:
            raise ManifestInvalid("duplicate_descriptor", {"path": f"style_assets[{index}]"})
        seen.add(str(role))
        roles.add(str(role))
    if "font_css" not in roles:
        raise ManifestInvalid("style_assets_invalid", {"field": "font_css"})


def _validate_licence(value: object, path: str) -> None:
    if not isinstance(value, Mapping):
        raise ManifestInvalid("licence_invalid", {"path": path})
    if not _is_text(value.get("spdx")):
        raise ManifestInvalid("licence_invalid", {"path": path})
    if not _is_text(value.get("file")):
        raise ManifestInvalid("licence_invalid", {"path": path})
    _check_descriptor(value, path, media_type=LICENCE_MEDIA_TYPE)


def _validate_fonts(value: object) -> None:
    if not isinstance(value, list):
        raise ManifestInvalid("fonts_invalid", {})
    seen: set[tuple[str, str]] = set()
    for index, raw in enumerate(value):
        path = f"fonts[{index}]"
        font = _check_descriptor(raw, path)
        face = font.get("face")
        if not _is_text(face):
            raise ManifestInvalid("fonts_invalid", {"path": path, "field": "face"})
        if not _is_text(font.get("family")):
            raise ManifestInvalid("fonts_invalid", {"path": path, "field": "family"})
        if face == "native":
            if not _is_text(font.get("frame")):
                raise ManifestInvalid("fonts_invalid", {"path": path, "field": "frame"})
            key = (str(face), str(font.get("frame")))
        else:
            if not _is_text(font.get("file")):
                raise ManifestInvalid("fonts_invalid", {"path": path, "field": "file"})
            _validate_licence(font.get("licence"), f"{path}.licence")
            key = (str(face), str(font.get("file")))
        if key in seen:
            raise ManifestInvalid("duplicate_descriptor", {"path": path})
        seen.add(key)


def _validate_assets(value: object, mode: str) -> None:
    if not isinstance(value, list):
        raise ManifestInvalid("assets_invalid", {})
    seen: set[str] = set()
    for index, raw in enumerate(value):
        path = f"assets[{index}]"
        if not isinstance(raw, Mapping):
            raise ManifestInvalid("assets_invalid", {"path": path})
        if raw.get("role") != "picture":
            raise ManifestInvalid("assets_invalid", {"path": path, "field": "role"})
        locator = raw.get("locator_sha256")
        if not _is_digest(locator):
            raise ManifestInvalid("bad_digest", {"path": path})
        if not isinstance(raw.get("origin"), str):
            raise ManifestInvalid("assets_invalid", {"path": path, "field": "origin"})
        if (
            "source_url" in raw
            and raw.get("source_url") is not None
            and not _is_text(raw.get("source_url"))
        ):
            raise ManifestInvalid("assets_invalid", {"path": path, "field": "source_url"})
        reference_only = raw.get("reference_only")
        required = raw.get("required")
        if not isinstance(reference_only, bool) or not isinstance(required, bool):
            raise ManifestInvalid("assets_invalid", {"path": path})
        annotations = raw.get("annotations")
        if annotations is not None:
            _check_annotations(annotations, f"{path}.annotations")
        if mode == "permanent":
            if reference_only or not required:
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "required"})
            if not _is_text(raw.get("mediaType")):
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "mediaType"})
            if not _is_digest(raw.get("digest")):
                raise ManifestInvalid("bad_digest", {"path": path})
            size = raw.get("size")
            if not _is_safe_int(size) or size < 0:
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "size"})
        elif reference_only:
            if required:
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "reference_only"})
            if raw.get("digest") is not None or raw.get("mediaType") is not None:
                raise ManifestInvalid("assets_invalid", {"path": path})
            if raw.get("size") is not None:
                raise ManifestInvalid("assets_invalid", {"path": path})
        else:
            if required:
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "required"})
            if not _is_text(raw.get("mediaType")):
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "mediaType"})
            if not _is_digest(raw.get("digest")):
                raise ManifestInvalid("bad_digest", {"path": path})
            size = raw.get("size")
            if not _is_safe_int(size) or size < 0:
                raise ManifestInvalid("assets_invalid", {"path": path, "field": "size"})
        if str(locator) in seen:
            raise ManifestInvalid("duplicate_descriptor", {"path": path})
        seen.add(str(locator))


def _validate_inclusions(value: object) -> None:
    if not isinstance(value, list):
        raise ManifestInvalid("inclusions_invalid", {})
    seen: set[str] = set()
    keys: list[tuple[str, int, str]] = []
    for index, raw in enumerate(value):
        path = f"inclusions[{index}]"
        if not isinstance(raw, Mapping):
            raise ManifestInvalid("inclusions_invalid", {"path": path})
        for field in ("item_version_id", "item_id", "source_id"):
            if not _uuid_text(raw.get(field)):
                raise ManifestInvalid("inclusions_invalid", {"path": path, "field": field})
        if not _is_text(raw.get("group")):
            raise ManifestInvalid("inclusions_invalid", {"path": path, "field": "group"})
        position = raw.get("position")
        if not _is_safe_int(position) or position < 0:
            raise ManifestInvalid("inclusions_invalid", {"path": path, "field": "position"})
        if not _is_digest(raw.get("reasons_digest")):
            raise ManifestInvalid("bad_digest", {"path": path})
        version_id = str(raw.get("item_version_id"))
        if version_id in seen:
            raise ManifestInvalid("duplicate_descriptor", {"path": path})
        seen.add(version_id)
        keys.append((str(raw.get("group")), int(position), version_id))
    if keys != sorted(keys):
        raise ManifestInvalid("inclusions_unsorted", {})


def _is_plain_manifest(value: object) -> bool:
    if type(value) is dict:
        return all(
            isinstance(key, str) and _is_plain_manifest(child) for key, child in value.items()
        )
    if type(value) is list:
        return all(_is_plain_manifest(child) for child in value)
    return type(value) in (str, int, bool, type(None))


def _same_manifest(left: object, right: object) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict) and isinstance(right, dict):
        return len(left) == len(right) and all(
            isinstance(key, str) and key in right and _same_manifest(value, right[key])
            for key, value in left.items()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _same_manifest(a, b) for a, b in zip(left, right, strict=True)
        )
    return left == right


def _cached_manifest(manifest: Mapping[str, object], key: str) -> bool:
    with _VALIDATION_CACHE_LOCK:
        snapshot = _VALIDATION_CACHE.get(key)
        if snapshot is None:
            return False
        _VALIDATION_CACHE.move_to_end(key)
    return _same_manifest(manifest, snapshot)


def _remember_manifest(manifest: Mapping[str, object], key: str) -> None:
    if type(manifest) is not dict or not _is_plain_manifest(manifest):
        return
    snapshot = deepcopy(manifest)
    with _VALIDATION_CACHE_LOCK:
        _VALIDATION_CACHE[key] = snapshot
        _VALIDATION_CACHE.move_to_end(key)
        while len(_VALIDATION_CACHE) > _VALIDATION_CACHE_LIMIT:
            _VALIDATION_CACHE.popitem(last=False)


def validate_manifest(manifest: object) -> Mapping[str, object]:
    """Validate a stored or freshly built manifest; raise ManifestInvalid on any breach."""
    if not isinstance(manifest, Mapping):
        raise ManifestInvalid("not_object", {})
    cache_key: str | None = None
    if type(manifest) is dict:
        declared = manifest.get("manifest_digest")
        if isinstance(declared, str) and _is_digest(declared):
            cache_key = declared
            if _cached_manifest(manifest, cache_key):
                return manifest
    _check_no_floats(manifest, "manifest", "manifest")
    for key in ("manifest_version", "manifest_digest", *RETENTION_ROOT_KEYS):
        if key not in manifest:
            raise ManifestInvalid("missing_field", {"field": key})
    version = manifest.get("manifest_version")
    if version != MANIFEST_VERSION or isinstance(version, bool):
        raise ManifestInvalid("manifest_version", {})
    if not _is_digest(manifest.get("manifest_digest")):
        raise ManifestInvalid("bad_digest", {"field": "manifest_digest"})
    _validate_edition(manifest.get("edition"))
    _validate_contracts(manifest.get("contracts"))
    mode = _validate_retention(manifest.get("retention"))
    _validate_snapshots(manifest.get("snapshots"))
    _validate_parts(manifest.get("parts"))
    _validate_style_assets(manifest.get("style_assets"))
    _validate_fonts(manifest.get("fonts"))
    _validate_assets(manifest.get("assets"), mode)
    _validate_inclusions(manifest.get("inclusions"))
    if compute_manifest_digest(manifest) != manifest.get("manifest_digest"):
        raise ManifestInvalid("manifest_digest_mismatch", {})
    if cache_key is not None:
        _remember_manifest(manifest, cache_key)
    return manifest


def part_descriptor(
    *,
    role: str,
    frame: str,
    digest: str,
    size: int,
    page_n: int | None = None,
) -> dict[str, object]:
    annotations = {
        "org.thedailytea.frame": frame,
        **({"org.thedailytea.page_n": str(page_n)} if page_n is not None else {}),
    }
    descriptor: dict[str, object] = {
        "mediaType": PLAN_MEDIA_TYPE if role == "plan" else WIRE_MEDIA_TYPE,
        "digest": digest,
        "size": size,
        "role": role,
        "frame": frame,
        "annotations": annotations,
    }
    if page_n is not None:
        descriptor["page_n"] = page_n
    return descriptor
