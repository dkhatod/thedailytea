"""Which picture a plan draws is a source photograph or trusted generated paper art.

The two draw differently and own differently. A source photograph proves its exact asset
address against the item whose picture it is; generated paper art is ground furniture, owns
no item, and states the words a reader can hear in its place.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, Reason
from .picture_facts import of
from .renditions import forms_for, provable

if TYPE_CHECKING:
    from .blocks import Picture

PictureClass = Literal["generated", "source", "other"]

GENERATED_ART_PREFIX = "data:image/svg+xml;charset=utf-8,"
SHA256_HEX = r"^[0-9a-f]{64}$"


class PictureBinding(CuratedModel):
    """What a picture primitive binds to its source: its frozen digest and placeholder policy."""

    picture_digest: str | None = Field(
        default=None,
        pattern=SHA256_HEX,
        description="The SHA-256 digest of the source bytes the edition bound, when measured.",
    )
    picture_placeholder: bool = Field(
        default=False,
        description="A labelled placeholder plate for a bound source that could not be drawn.",
    )

    @model_validator(mode="after")
    def _placeholder_is_a_picture_plate(self) -> Self:
        if not self.picture_placeholder:
            return self
        if getattr(self, "type", None) != "picture":
            raise ValueError("only a picture primitive states a placeholder plate")
        if getattr(self, "src", None) is not None:
            raise ValueError("a placeholder plate draws no source address")
        return self


def _scheme(src: str) -> str:
    scheme, sep, _ = src.strip().partition(":")
    return scheme.casefold() if sep else ""


def picture_class(primitive: object) -> PictureClass:
    """Which kind of picture primitive this is: generated art, source photograph or other."""
    if getattr(primitive, "type", None) != "picture":
        return "other"
    src = getattr(primitive, "src", None)
    if isinstance(src, str):
        if src.startswith(GENERATED_ART_PREFIX):
            return "generated"
        if _scheme(src) in ("http", "https"):
            return "source"
    return "other"


def generated_art_problem(primitive: object) -> str | None:
    """Why a data or generated picture primitive breaks the generated-art contract, or None."""
    if getattr(primitive, "type", None) != "picture":
        return None
    src = getattr(primitive, "src", None)
    if not isinstance(src, str) or _scheme(src) != "data":
        return None
    if not src.startswith(GENERATED_ART_PREFIX):
        return "a data picture draws trusted generated SVG art, never another data address"
    if getattr(primitive, "role", None) != "ground":
        return "generated paper art is ground furniture"
    for name in ("item_id", "picture_item_id", "open_item_id"):
        if getattr(primitive, name, None) is not None:
            return f"generated paper art owns no {name}"
    if not str(getattr(primitive, "alt", None) or "").strip():
        return "generated paper art states its accessible description"
    if getattr(primitive, "clip", None) is not None:
        return "generated paper art is not clipped as a photograph"
    if getattr(primitive, "filter", None) is not None:
        return "generated paper art is not treated as a photograph"
    if getattr(primitive, "credit", None) is not None:
        return "generated paper art states no credit"
    if getattr(primitive, "picture_digest", None) is not None:
        return "generated paper art carries no picture digest"
    return None


def _addresses_of(picture: Picture) -> set[str]:
    urls = {picture.url} if picture.url else set()
    urls.update(one.url for one in of(picture).renditions)
    if picture.url:
        urls.update(one.url for one in forms_for(picture.url))
    return urls


def _owner_series(owner_id: str, facts: Mapping[str, Any]) -> set[str]:
    """The stated series whose pictures an owner id may prove, if any."""
    series: set[str] = set()
    for item in facts.values():
        item_series = getattr(item, "series_id", None)
        if item_series == owner_id and item_series:
            series.add(item_series)
        if item.item_id == owner_id and item_series:
            series.add(item_series)
        for entry in getattr(item, "entries", ()):
            entry_series = getattr(entry, "series_id", None)
            if entry_series and (entry_series == owner_id or entry.entry_id == owner_id):
                series.add(entry_series)
    return series


def owner_pictures(owner_id: str, facts: Mapping[str, Any]) -> tuple[Picture, ...]:
    """Every measured picture the stated owner can prove: an item's, an entry's or a series'."""
    series = _owner_series(owner_id, facts)
    found: list[Picture] = []
    for item in facts.values():
        direct_item = item.item_id == owner_id
        owned_item = direct_item or getattr(item, "series_id", None) in series
        if owned_item:
            if item.picture is not None:
                found.append(item.picture)
            found.extend(
                block.picture
                for block in item.body
                if getattr(block, "kind", None) == "image" and block.picture is not None
            )
        for entry in getattr(item, "entries", ()):
            entry_series = getattr(entry, "series_id", None)
            if (
                entry.entry_id == owner_id
                or entry_series in series
                or direct_item
                or (owned_item and not entry_series)
            ):
                if entry.picture is not None:
                    found.append(entry.picture)
                if entry.banner is not None:
                    found.append(entry.banner)
    return tuple(found)


def _proving_picture(src: str, pictures: tuple[Picture, ...]) -> Picture | None:
    for picture in pictures:
        if any(provable(stated, src) for stated in _addresses_of(picture)):
            return picture
    return None


def source_picture_of(
    src: str | None, owner_id: str | None, facts: Mapping[str, Any]
) -> Picture | None:
    """The owner's own picture record that proves this exact asset address, or None."""
    if not src or not owner_id:
        return None
    return _proving_picture(src, owner_pictures(owner_id, facts))


class PictureProvenance:
    """One facts mapping's memoised owner pictures and proved addresses.

    The rules stay in owner_pictures and source_picture_of; this request-scoped helper
    remembers their pure answers for one frozen facts mapping, so repeated plan checks over
    its candidates ask each owner and address once. A different facts mapping is a different
    instance and nothing outlives the request.
    """

    def __init__(self, facts: Mapping[str, Any]) -> None:
        self.facts = facts
        self._owned: dict[str, tuple[Picture, ...]] = {}
        self._sources: dict[tuple[str, str], Picture | None] = {}

    def owner_pictures(self, owner_id: str) -> tuple[Picture, ...]:
        if owner_id not in self._owned:
            self._owned[owner_id] = owner_pictures(owner_id, self.facts)
        return self._owned[owner_id]

    def source_picture_of(self, src: str | None, owner_id: str | None) -> Picture | None:
        if not src or not owner_id:
            return None
        key = (owner_id, src)
        if key not in self._sources:
            self._sources[key] = _proving_picture(src, self.owner_pictures(owner_id))
        return self._sources[key]


def proves_source(src: str | None, owner_id: str | None, facts: Mapping[str, Any]) -> bool:
    """Whether the stated owner's facts prove the exact asset address a picture draws."""
    return source_picture_of(src, owner_id, facts) is not None


def source_digest(drawn_url: str | None, measured: Picture) -> str | None:
    """The measured content digest only when the drawn address is the measured file itself."""
    if not drawn_url or drawn_url != measured.url:
        return None
    return of(measured).content_hash


def _tail(src: str | None) -> str:
    return (src or "").rsplit("/", 1)[-1][:60]


def source_picture_problem(
    primitive: object,
    facts: Mapping[str, Any],
    *,
    cache: PictureProvenance | None = None,
) -> Reason | None:
    """Why a picture primitive cannot prove its source binding, or None when it can."""
    if getattr(primitive, "type", None) != "picture":
        return None
    lookup = cache if cache is not None and cache.facts is facts else None
    kind = picture_class(primitive)
    if kind == "generated":
        return None
    owner = getattr(primitive, "picture_item_id", None)
    src = getattr(primitive, "src", None)
    if kind == "other":
        if getattr(primitive, "picture_placeholder", False):
            if not owner:
                owned = ()
            elif lookup is not None:
                owned = lookup.owner_pictures(owner)
            else:
                owned = owner_pictures(owner, facts)
            if not owned:
                return Reason(
                    kind="material",
                    code="picture.placeholder.owner_missing",
                    params={"owner": owner or ""},
                )
            credit = getattr(primitive, "credit", None)
            if credit is not None and not any(one.credit == credit for one in owned):
                return Reason(
                    kind="material",
                    code="picture.source.credit_mismatch",
                    params={"owner": owner or ""},
                )
            digest = getattr(primitive, "picture_digest", None)
            if digest is not None and not any(of(one).content_hash == digest for one in owned):
                return Reason(
                    kind="material",
                    code="picture.source.digest_mismatch",
                    params={"owner": owner or ""},
                )
        return None
    if not owner:
        return Reason(
            kind="material",
            code="picture.source.owner_missing",
            params={"src_tail": _tail(src)},
        )
    picture = (
        lookup.source_picture_of(src, owner)
        if lookup is not None
        else source_picture_of(src, owner, facts)
    )
    if picture is None:
        return Reason(
            kind="material",
            code="picture.source.unproven",
            params={"owner": owner, "src_tail": _tail(src)},
        )
    credit = getattr(primitive, "credit", None)
    if credit is not None and credit != picture.credit:
        return Reason(
            kind="material", code="picture.source.credit_mismatch", params={"owner": owner}
        )
    digest = getattr(primitive, "picture_digest", None)
    if digest is not None and digest != picture.facts.content_hash:
        return Reason(
            kind="material", code="picture.source.digest_mismatch", params={"owner": owner}
        )
    return None


__all__ = [
    "GENERATED_ART_PREFIX",
    "PictureBinding",
    "PictureClass",
    "PictureProvenance",
    "generated_art_problem",
    "owner_pictures",
    "picture_class",
    "proves_source",
    "source_digest",
    "source_picture_of",
    "source_picture_problem",
]
