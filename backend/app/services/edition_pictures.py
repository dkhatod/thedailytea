"""Edition-bound picture renditions: one readable recompressed copy kept with the edition.

The owner's custody decision keeps each printed picture readable with its edition without
promising a pixel-perfect original: publication reads the bytes already measured for the
picture, recompresses them through the existing Pillow WebP owner at the width the page asks
for, and stores the result with the edition together with its provenance, credit and digests.
The plan states the stored digest and pixels; the reader route serves only those exact stored
bytes, owner-scoped, and a missing or corrupt stored picture is a stated fallback rather than
a silent source refetch. A plan stored before edition custody keeps drawing as it did.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import io
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

from app.curated.contracts.edition_replay import (
    RecipeMissingRenditionBinding,
    RecipeRenditionBinding,
    RecipeStoredRenditionBinding,
)
from app.services import pictures
from app.services.artifact_contract import ManifestInvalid, sha256_digest
from app.services.picture_bytes_store import stored_origin
from app.services.picture_content_binding import known_digest
from app.services.picture_locators import locator_origin

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services.composed import Composed

TRANSFORM = "rendition-v1"
MEDIA_TYPE = "image/webp"
MAX_RENDITION_BYTES = 1_048_576
RENDITION_CACHE_CONTROL = "private, max-age=31536000, immutable"
READER_DENSITY = 2.0

_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_NAME = re.compile(r"^(?P<digest>[0-9a-f]{64})(?:\.webp)?$")
_PICTURE_SCHEME = ("http://", "https://")


class EditionPictureUnavailable(LookupError):
    """No stored edition picture for this reader: one opaque 404."""


def digest_of(name: str) -> str:
    """The digest an edition-picture request names, accepting the optional `.webp` suffix."""
    found = _NAME.match(name or "")
    if found is None:
        raise EditionPictureUnavailable("not an edition picture digest")
    return found.group("digest")


def _edition_uuid(edition_id: object) -> uuid.UUID:
    try:
        return uuid.UUID(str(edition_id))
    except (ValueError, AttributeError) as error:
        raise ValueError("an edition picture needs an edition id") from error


def _locator_of(primitive: Mapping[str, Any]) -> str | None:
    value = primitive.get("src")
    if isinstance(value, str) and value.startswith(_PICTURE_SCHEME):
        return value
    return None


def _render(body: bytes, width: int) -> tuple[bytes, tuple[int, int]]:
    from PIL import Image

    rendered = pictures.resize(body, width)
    with Image.open(io.BytesIO(rendered)) as image:
        return rendered, (image.width, image.height)


def _scale_native(primitive: Mapping[str, Any]) -> tuple[int, int] | None:
    scale = primitive.get("picture_scale")
    native = scale.get("native_px") if isinstance(scale, Mapping) else None
    if (
        isinstance(native, (list, tuple))
        and len(native) == 2
        and all(isinstance(one, int) and not isinstance(one, bool) and one > 0 for one in native)
    ):
        return (native[0], native[1])
    return None


def _rendition(primitive: Mapping[str, Any]) -> dict[str, object]:
    existing = primitive.get("picture_rendition")
    if isinstance(existing, Mapping):
        return dict(existing)
    native = _scale_native(primitive)
    width = max(1, int(primitive.get("w_px") or 1))
    height = max(1, int(primitive.get("h_px") or 1))
    return {
        "w_px": native[0] if native else width,
        "h_px": native[1] if native else height,
        "box_px": [width, height],
        "content_box": None,
    }


def _append_reason(primitive: dict[str, Any], reason: dict[str, object]) -> None:
    scale = primitive.get("picture_scale")
    if not isinstance(scale, dict):
        return
    reasons = list(scale.get("reasons") or [])
    reasons.append(reason)
    scale["reasons"] = reasons


def attach_rendition(
    primitive: dict[str, Any],
    *,
    state: str,
    cause: str | None = None,
    source_digest: str | None = None,
    digest: str | None = None,
    stored_px: tuple[int, int] | None = None,
    rendered_bytes: int | None = None,
) -> None:
    rendition = _rendition(primitive)
    rendition.update(
        {
            "state": state,
            "digest": digest,
            "source_digest": source_digest,
            "transform": TRANSFORM if state == "stored" else None,
            "media_type": MEDIA_TYPE if state == "stored" else None,
            "stored_px": list(stored_px) if state == "stored" and stored_px else None,
        }
    )
    primitive["picture_rendition"] = rendition
    if state == "stored":
        reason: dict[str, object] = {
            "kind": "art",
            "code": "art.rendition.stored",
            "params": {
                "transform": TRANSFORM,
                "digest": digest or "",
                "source_digest": source_digest or "",
                "px": f"{stored_px[0]}x{stored_px[1]}" if stored_px else "unstated",
                "bytes": rendered_bytes or 0,
            },
        }
    else:
        reason = {
            "kind": "art",
            "code": "art.rendition.missing",
            "params": {"cause": cause or "source_unavailable"},
        }
    _append_reason(primitive, reason)


async def _source(
    primitive: Mapping[str, Any], locator: str
) -> tuple[bytes | None, str | None, str | None, str | None, str | None]:
    """The bytes to recompress and their provenance, or why they are unavailable."""
    scale = primitive.get("picture_scale")
    enlarged = scale if isinstance(scale, Mapping) else {}
    transform = enlarged.get("enlarged_transform")
    source_digest = enlarged.get("source_digest")
    artifact = enlarged.get("artifact_digest")
    if enlarged.get("px_source") == "enlarged" or (transform is not None and artifact is not None):
        if (
            not isinstance(transform, str)
            or transform not in ("enlarge-v3",)
            or not isinstance(source_digest, str)
            or not _DIGEST.match(source_digest)
            or not isinstance(artifact, str)
            or not _DIGEST.match(artifact)
        ):
            return None, None, None, None, "derived_unavailable"
        from app.services.derived_pictures import Store

        try:
            plate = Store.at().record(source_digest, transform)
        except (OSError, ValueError):
            plate = None
        if plate is None or plate.artifact_digest != artifact:
            return None, None, None, None, "derived_unavailable"
        return plate.body, source_digest, artifact, transform, None
    body = stored_origin(locator)
    if body is None:
        known = known_digest(locator)
        if known is None:
            return None, None, None, None, None
        return None, known, None, None, "source_unavailable"
    digest = hashlib.sha256(body).hexdigest()
    known = known_digest(locator)
    if known is not None and known != digest:
        return None, known, None, None, "source_changed"
    return body, digest, digest, None, None


async def bind_plans(
    *, edition_id: object, page_plans: Mapping[str, Mapping[str, object]]
) -> tuple[dict[str, dict[str, object]], tuple[dict[str, object], ...]]:
    """Store one readable rendition per printed picture and state its identity on the plan."""
    edition = _edition_uuid(edition_id)
    enriched = copy.deepcopy({frame: dict(plan) for frame, plan in page_plans.items()})
    groups: dict[str, list[tuple[dict[str, Any], int | None]]] = {}
    for document in enriched.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                current = primitive.get("picture_rendition")
                if isinstance(current, Mapping) and current.get("state") in ("stored", "missing"):
                    continue
                locator = _locator_of(primitive)
                if locator is None:
                    continue
                width = int(primitive.get("w_px") or 0)
                groups.setdefault(locator, []).append((primitive, width if width > 0 else None))
    rows: dict[str, dict[str, object]] = {}
    rendered_cache: dict[tuple[str, int], tuple[bytes, tuple[int, int]]] = {}
    for locator, members in sorted(groups.items()):
        first = members[0][0]
        body, source_digest, input_digest, source_transform, cause = await _source(first, locator)
        if body is None and cause is None:
            continue
        known = source_digest if source_digest and _DIGEST.match(source_digest) else None
        if body is None or input_digest is None or source_digest is None:
            for primitive, _width in members:
                attach_rendition(
                    primitive,
                    state="missing",
                    cause=cause or "source_unavailable",
                    source_digest=known,
                )
            continue
        widths = [width for _primitive, width in members if width is not None]
        target = (
            max(pictures.width_for(width, READER_DENSITY) for width in widths)
            if widths
            else pictures.WIDTHS[-1]
        )
        cache_key = (input_digest, target)
        rendered: bytes | None
        dims: tuple[int, int] | None
        try:
            if cache_key in rendered_cache:
                rendered, dims = rendered_cache[cache_key]
            else:
                rendered, dims = await asyncio.to_thread(_render, body, target)
                rendered_cache[cache_key] = (rendered, dims)
        except Exception:
            rendered, dims = None, None
        if rendered is None or dims is None:
            for primitive, _width in members:
                attach_rendition(
                    primitive,
                    state="missing",
                    cause="not_decodable",
                    source_digest=source_digest,
                )
            continue
        if not rendered or len(rendered) > MAX_RENDITION_BYTES:
            for primitive, _width in members:
                attach_rendition(
                    primitive,
                    state="missing",
                    cause="too_large",
                    source_digest=source_digest,
                )
            continue
        digest = hashlib.sha256(rendered).hexdigest()
        rows.setdefault(
            digest,
            {
                "edition_id": edition,
                "digest": digest,
                "source_digest": source_digest,
                "input_digest": input_digest,
                "transform": TRANSFORM,
                "source_transform": source_transform,
                "source_url": locator,
                "credit": first.get("credit") if isinstance(first.get("credit"), str) else None,
                "media_type": MEDIA_TYPE,
                "width_px": dims[0],
                "height_px": dims[1],
                "bytes": rendered,
            },
        )
        for primitive, _width in members:
            attach_rendition(
                primitive,
                state="stored",
                source_digest=source_digest,
                digest=digest,
                stored_px=dims,
                rendered_bytes=len(rendered),
            )
    return enriched, tuple(rows[key] for key in sorted(rows))


def _missing_cause(primitive: Mapping[str, Any]) -> str:
    scale = primitive.get("picture_scale")
    reasons = scale.get("reasons") if isinstance(scale, Mapping) else None
    for one in reasons if isinstance(reasons, list) else []:
        if isinstance(one, Mapping) and one.get("code") == "art.rendition.missing":
            params = one.get("params")
            cause = params.get("cause") if isinstance(params, Mapping) else None
            if isinstance(cause, str):
                return cause
    return "source_unavailable"


def rendition_bindings(
    page_plans: Mapping[str, Mapping[str, object]],
    rows: Sequence[Mapping[str, object]],
) -> tuple[RecipeRenditionBinding, ...] | None:
    """Freeze one sorted digest-only binding for every printed bound picture locator."""
    by_digest = {str(row["digest"]): row for row in rows}
    found: dict[str, RecipeRenditionBinding] = {}
    for document in page_plans.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                locator = _locator_of(primitive)
                if locator is None:
                    continue
                rendition = primitive.get("picture_rendition")
                if not isinstance(rendition, Mapping):
                    continue
                state = rendition.get("state")
                address = sha256_digest(locator.encode("utf-8")).removeprefix("sha256:")
                if state == "stored":
                    digest = str(rendition.get("digest") or "")
                    row = by_digest.get(digest)
                    if row is None:
                        raise ManifestInvalid("pictures_mismatch", {"failure": "missing_row"})
                    candidate: RecipeRenditionBinding = RecipeStoredRenditionBinding.model_validate(
                        {
                            "address_sha256": address,
                            "digest": digest,
                            "source_digest": row["source_digest"],
                            "input_digest": row["input_digest"],
                            "transform": row["transform"],
                            "media_type": row["media_type"],
                            "stored_px": [row["width_px"], row["height_px"]],
                            "bytes": len(cast("bytes", row["bytes"])),
                        }
                    )
                elif state == "missing":
                    source_digest = rendition.get("source_digest")
                    candidate = RecipeMissingRenditionBinding.model_validate(
                        {
                            "address_sha256": address,
                            "cause": _missing_cause(primitive),
                            "source_digest": source_digest
                            if isinstance(source_digest, str)
                            else None,
                        }
                    )
                else:
                    continue
                existing = found.get(address)
                if existing is not None and existing != candidate:
                    raise ManifestInvalid("pictures_mismatch", {"failure": "conflicting_locator"})
                found[address] = candidate
    if not found:
        return None
    return tuple(found[key] for key in sorted(found))


def _safe_annotations(
    *,
    state: str,
    credit: object,
    source_digest: object,
    transform: object,
    stored_px: tuple[int, int] | None,
) -> dict[str, str]:
    annotations = {"org.thedailytea.state": state}
    if isinstance(credit, str) and credit:
        annotations["org.thedailytea.credit"] = credit
    if isinstance(source_digest, str) and _DIGEST.match(source_digest):
        annotations["org.thedailytea.source_digest"] = source_digest
    if isinstance(transform, str) and transform:
        annotations["org.thedailytea.rendition"] = transform
    if stored_px is not None:
        annotations["org.thedailytea.stored_px"] = f"{stored_px[0]}x{stored_px[1]}"
    return annotations


def manifest_assets(
    page_plans: Mapping[str, Mapping[str, object]],
    rows: Sequence[Mapping[str, object]],
) -> dict[str, dict[str, object]]:
    """The manifest asset rows for edition-bound pictures, keyed by locator digest.

    A stored rendition is a non-reference, optional descriptor (its bytes live in the edition's
    stored pictures and its portable bundle); a missing one stays reference-only with its state
    and provenance annotations so the manifest states the fallback.
    """
    by_digest = {str(row["digest"]): row for row in rows}
    found: dict[str, dict[str, object]] = {}
    for document in page_plans.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                locator = _locator_of(primitive)
                rendition = primitive.get("picture_rendition")
                if locator is None or not isinstance(rendition, Mapping):
                    continue
                state = rendition.get("state")
                if state not in ("stored", "missing"):
                    continue
                locator_sha = sha256_digest(locator.encode("utf-8"))
                if locator_sha in found and found[locator_sha]["reference_only"] is False:
                    continue
                origin, safe_url = locator_origin(locator)
                credit = primitive.get("credit")
                if state == "stored":
                    digest = str(rendition.get("digest") or "")
                    row = by_digest.get(digest)
                    if row is None:
                        continue
                    body = cast("bytes", row["bytes"])
                    stored = (
                        int(str(row["width_px"])),
                        int(str(row["height_px"])),
                    )
                    asset: dict[str, object] = {
                        "role": "picture",
                        "reference_only": False,
                        "required": False,
                        "locator_sha256": locator_sha,
                        "origin": origin,
                        "mediaType": MEDIA_TYPE,
                        "digest": sha256_digest(body),
                        "size": len(body),
                        "annotations": _safe_annotations(
                            state="ready",
                            credit=credit,
                            source_digest=row.get("source_digest"),
                            transform=TRANSFORM,
                            stored_px=stored,
                        ),
                    }
                else:
                    asset = {
                        "role": "picture",
                        "reference_only": True,
                        "required": False,
                        "locator_sha256": locator_sha,
                        "origin": origin,
                        "mediaType": None,
                        "digest": None,
                        "size": None,
                        "annotations": _safe_annotations(
                            state="missing",
                            credit=credit,
                            source_digest=rendition.get("source_digest"),
                            transform=None,
                            stored_px=None,
                        ),
                    }
                if safe_url is not None:
                    asset["source_url"] = safe_url
                found[locator_sha] = asset
    return found


def check_picture_rows(
    page_plans: Mapping[str, Mapping[str, object]],
    rows: Sequence[Mapping[str, object]],
) -> None:
    """Refuse a plan whose stated rendition and stored rows disagree, before publication."""
    by_digest = {str(row["digest"]): row for row in rows}
    referenced: set[str] = set()
    for document in page_plans.values():
        pages = document.get("pages")
        for page in pages if isinstance(pages, list) else []:
            if not isinstance(page, dict):
                continue
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if not isinstance(primitive, dict) or primitive.get("type") != "picture":
                    continue
                rendition = primitive.get("picture_rendition")
                if not isinstance(rendition, Mapping):
                    continue
                state = rendition.get("state")
                if state == "stored":
                    digest = rendition.get("digest")
                    row = by_digest.get(str(digest)) if isinstance(digest, str) else None
                    if row is None:
                        raise ManifestInvalid("pictures_mismatch", {"failure": "missing_row"})
                    if (
                        hashlib.sha256(cast("bytes", row["bytes"])).hexdigest() != digest
                        or row.get("source_digest") != rendition.get("source_digest")
                        or row.get("transform") != rendition.get("transform")
                    ):
                        raise ManifestInvalid("pictures_mismatch", {"failure": "identity"})
                    referenced.add(str(digest))
                elif state == "missing" and rendition.get("digest") is not None:
                    raise ManifestInvalid("pictures_mismatch", {"failure": "missing_state"})
    if set(by_digest) != referenced:
        raise ManifestInvalid("pictures_mismatch", {"failure": "unreferenced_row"})


async def bind_edition_pictures(composed: Composed) -> Composed:
    """Bind every printed source picture to a stored edition rendition before publication."""
    plans, rows = await bind_plans(
        edition_id=composed.edition_id, page_plans=composed.page_plans or {}
    )
    return replace(composed, page_plans=plans, picture_rows=rows)


async def served_for(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    name: str,
) -> bytes:
    """One reader's stored edition picture, verified by digest, with no source read."""
    from app.repositories.edition_pictures import EditionPictureRepo

    digest = digest_of(name)
    repo = EditionPictureRepo(session, user_id=user_id)
    row = await repo.read(edition_id=edition_id, digest=digest)
    if row is None:
        raise EditionPictureUnavailable("no such edition picture")
    body = row.get("bytes")
    if (
        not isinstance(body, (bytes, bytearray))
        or not body
        or row.get("digest") != digest
        or row.get("media_type") != MEDIA_TYPE
        or hashlib.sha256(bytes(body)).hexdigest() != digest
    ):
        raise EditionPictureUnavailable("the stored edition picture does not verify")
    return bytes(body)


__all__ = [
    "MAX_RENDITION_BYTES",
    "MEDIA_TYPE",
    "RENDITION_CACHE_CONTROL",
    "TRANSFORM",
    "EditionPictureUnavailable",
    "attach_rendition",
    "bind_edition_pictures",
    "bind_plans",
    "check_picture_rows",
    "digest_of",
    "manifest_assets",
    "rendition_bindings",
    "served_for",
]
