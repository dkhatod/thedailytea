"""Taizen: one anime's art material, keyed by its AniList id (docs/plugins.md).

`GET https://taizen.moe/api/v1/anime/{anilist_id}` is open, keyless and rate limited per IP
(120/minute for /api/v1, 120/minute separately for GraphQL). The REST answer is cached at
Taizen's edge for 15 minutes; the plugin sends one GET and no key or account.

Terms (https://taizen.moe/terms, updated 25 November 2026) allow commercial use, forbid a
rival tracker, and require the footer credit `Data from Taizen` linking to
https://taizen.moe on every page or view that shows the data. This plugin writes the exact
credit as `source_name` and beside every picture. The underlying artwork stays its owners'
and Taizen mirrors it; see docs/third-party-assets.md.

The plugin maps Taizen's fields to the existing source Picture contract: cover and cover-xl
as the lead `image` / `image_extra_large`, the banner as `banner_image`, the transparent
clear art and key art as fallbacks for the gallery, and each mirrored `artwork` row as an
image block with its source-stated picture kind. The primary `/i/a/{id}/logo` URL is kept
in the payload but is not offered as a story picture: the source-chrome rule refuses a
`/logo` address, and the gallery's source-stated `HDTVLOGO` title treatment is the offered
title card. Episode stills are bounded (default 6, `stills` 0 leaves them out). Nothing here
fetches an image byte, draws a cutout or invents a missing field.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

from thedailytea_sdk.feedparse import http_failure
from thedailytea_sdk.sdk import FetchResult, Item, TypedFailure

API_URL = "https://taizen.moe/api/v1/anime/{anilist_id}"
SITE_URL = "https://taizen.moe/anime/{anilist_id}"
# why: Taizen terms require the exact footer credit "Data from Taizen" · docs/third-party-assets.md
CREDIT = "Data from Taizen"
CAPTION_CREDIT = f"Illustration: {CREDIT}"
MAX_ARTWORK = 24
MAX_STILLS = 12
DEFAULT_ARTWORK = 12
DEFAULT_STILLS = 6
_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_SOURCE_CREDIT = re.compile(r"^\(\s*source:.*\)$", re.IGNORECASE)

# why: Taizen artwork types map to closed PictureKind values · docs/plugins.md
_ARTWORK_KINDS: dict[str, tuple[str, str]] = {
    "HDCLEARART": ("illustration", "Character art"),
    "CLEARART": ("illustration", "Character art"),
    "CHARACTERART": ("illustration", "Character art"),
    "HDTVLOGO": ("title_card", "Title treatment"),
    "CLEARLOGO": ("title_card", "Title treatment"),
    "SHOW4KBACKGROUND": ("key art", "Background art"),
    "SHOWBACKGROUND": ("key art", "Background art"),
    "TVPOSTER": ("key art", "Poster"),
    "SEASONPOSTER": ("key art", "Poster"),
    "TVBANNER": ("key art", "Banner art"),
    "SEASONBANNER": ("key art", "Banner art"),
    "TVTHUMB": ("key art", "Key art"),
    "SEASONTHUMB": ("key art", "Key art"),
    "TVSQUARE": ("key art", "Key art"),
}


@dataclass(frozen=True)
class Config:
    """The settings one fetch uses, already validated."""

    anilist_id: int
    artwork: int
    stills: int


def _int_in(value: object, low: int, high: int) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high:
        return value
    return None


def _config(config: dict[str, object]) -> Config | TypedFailure:
    anilist_id = _int_in(config.get("anilist_id"), 1, 2_147_483_647)
    if anilist_id is None:
        return TypedFailure("schema_violation", "config.anilist_id is missing or out of range")
    artwork = _int_in(config.get("artwork", DEFAULT_ARTWORK), 0, MAX_ARTWORK)
    if artwork is None:
        return TypedFailure("schema_violation", "config.artwork is out of range")
    stills = _int_in(config.get("stills", DEFAULT_STILLS), 0, MAX_STILLS)
    if stills is None:
        return TypedFailure("schema_violation", "config.stills is out of range")
    return Config(anilist_id=anilist_id, artwork=artwork, stills=stills)


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _taizen_url(value: object) -> str | None:
    """One absolute URL on taizen.moe, else None: a source slot never points elsewhere."""
    url = _text(value)
    if url is None:
        return None
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname != "taizen.moe"
        or parts.username
        or parts.password
    ):
        return None
    return url


def _title_of(data: dict) -> str:
    titles = data.get("title")
    if not isinstance(titles, dict):
        return ""
    for key in ("preferred", "english", "romaji", "native"):
        value = _text(titles.get(key))
        if value:
            return value
    return ""


def _titles_of(data: dict) -> dict[str, str]:
    titles = data.get("title")
    if not isinstance(titles, dict):
        return {}
    return {
        key: value
        for key in ("english", "romaji", "native")
        if (value := _text(titles.get(key))) is not None
    }


def _studio_of(data: dict) -> str | None:
    studios = data.get("studios")
    for row in studios if isinstance(studios, list) else []:
        if not isinstance(row, dict) or row.get("isMain") is not True:
            continue
        studio = row.get("studio")
        if not isinstance(studio, dict) or studio.get("isAnimationStudio") is not True:
            continue
        name = _text(studio.get("name"))
        if name:
            return name
    return None


def _colour_of(data: dict) -> str | None:
    cover = data.get("coverImage")
    colour = _text(cover.get("color")) if isinstance(cover, dict) else None
    return colour if colour is not None and _HEX_COLOR.fullmatch(colour) else None


def _picture(url: object, alt: str, kind: str) -> dict[str, str] | None:
    safe = _taizen_url(url)
    if safe is None:
        return None
    return {"url": safe, "alt": alt, "credit": CREDIT, "kind": kind}


def _cover_pair(data: dict, title: str) -> tuple[dict[str, str] | None, dict[str, str] | None]:
    cover = data.get("coverImage")
    if not isinstance(cover, dict):
        return None, None
    extra = _picture(cover.get("extraLarge"), f"Cover of {title}", "key art")
    main = None
    for key in ("large", "medium", "extraLarge"):
        main = _picture(cover.get(key), f"Cover of {title}", "key art")
        if main is not None:
            break
    if main is not None and extra is not None and main["url"] == extra["url"]:
        extra = None
    return main, extra


def _artwork_rows(data: dict) -> list[dict[str, object]]:
    rows = data.get("artwork")
    kept: list[dict[str, object]] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        row_id = row.get("id")
        row_type = _text(row.get("type"))
        url = _taizen_url(row.get("url"))
        if (
            not isinstance(row_id, int)
            or isinstance(row_id, bool)
            or row_type is None
            or url is None
        ):
            continue
        lang = _text(row.get("lang"))
        likes = row.get("likes")
        kept.append(
            {
                "id": row_id,
                "type": row_type,
                "url": url,
                "lang": lang,
                "likes": likes if isinstance(likes, int) and not isinstance(likes, bool) else None,
            }
        )
    return kept


def _description_blocks(raw: object) -> list[dict[str, object]]:
    text = _text(raw) if isinstance(raw, str) else None
    if text is None:
        return []
    blocks: list[dict[str, object]] = []
    for paragraph in re.split(r"\n\s*\n", text):
        kept = " ".join(paragraph.split()).strip()
        if not kept or _SOURCE_CREDIT.match(kept):
            continue
        blocks.append({"kind": "paragraph", "text": kept})
    return blocks


def _image_block(picture: dict[str, str], figcaption: str = CAPTION_CREDIT) -> dict[str, object]:
    return {
        "kind": "image",
        "url": picture["url"],
        "alt": picture["alt"],
        "credit": picture["credit"],
        "figcaption": figcaption,
        "picture_kind": picture["kind"],
    }


def _artwork_material(row: dict[str, object], title: str) -> tuple[dict[str, str], str, str] | None:
    row_type = str(row["type"])
    mapping = _ARTWORK_KINDS.get(row_type)
    url = _taizen_url(row["url"])
    if mapping is None or url is None:
        return None
    kind, label = mapping
    picture = {"url": url, "alt": f"{label} of {title}", "credit": CREDIT, "kind": kind}
    return picture, row_type, label


def _body_blocks(
    data: dict,
    title: str,
    artwork: list[dict[str, object]],
    artwork_limit: int,
    still_limit: int,
) -> list[dict[str, object]]:
    blocks = _description_blocks(data.get("description"))
    used: set[str] = set()
    covered: set[str] = set()

    def key_of(url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.netloc}/{parts.path}".casefold()

    def add(picture: dict[str, str], figcaption: str = CAPTION_CREDIT) -> None:
        key = key_of(picture["url"])
        if key in used:
            return
        used.add(key)
        blocks.append(_image_block(picture, figcaption))

    banner = _picture(data.get("bannerImage"), f"Banner of {title}", "key art")
    if banner is not None:
        add(banner)

    clear_art = _picture(data.get("clearArt"), f"Character art of {title}", "illustration")
    if clear_art is not None:
        add(clear_art)
        covered.update({"HDCLEARART", "CLEARART"})
    key_art = _picture(data.get("art"), f"Key art of {title}", "key art")
    if key_art is not None:
        add(key_art)
        covered.update({"SHOW4KBACKGROUND", "SHOWBACKGROUND"})

    selected: list[tuple[dict[str, object], dict[str, str], str, str]] = []
    for row in artwork:
        if len(selected) >= artwork_limit:
            break
        if str(row.get("type")) in covered:
            continue
        material = _artwork_material(row, title)
        if material is None:
            continue
        picture, row_type, label = material
        selected.append((row, picture, row_type, label))
    for _row, picture, row_type, _label in selected:
        add(picture)
        covered.add(row_type)

    episodes = data.get("episodeList")
    stills: list[tuple[int, str]] = []
    for row in episodes if isinstance(episodes, list) else []:
        if not isinstance(row, dict):
            continue
        number = row.get("number")
        image = _taizen_url(row.get("image"))
        if isinstance(number, int) and not isinstance(number, bool) and number > 0 and image:
            stills.append((number, image))
    stills.sort(key=lambda one: one[0], reverse=True)
    for number, image in stills[:still_limit]:
        picture = {
            "url": image,
            "alt": f"Still from episode {number} of {title}",
            "credit": CREDIT,
            "kind": "illustration",
        }
        add(picture, f"Episode {number} still. {CAPTION_CREDIT}")
    return blocks


def _updated_at(data: dict) -> str | None:
    value = data.get("updatedAt")
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        return None
    return datetime.fromtimestamp(value, tz=UTC).isoformat()


def _item(data: dict, config: Config) -> Item | None:
    """The one item a record states, or None for an adult title the catalogue never prints."""
    if data.get("isAdult") is not False:
        return None
    record_id = data.get("id")
    if (
        not isinstance(record_id, int)
        or isinstance(record_id, bool)
        or record_id != config.anilist_id
    ):
        raise ValueError("taizen answered another record")
    title = _title_of(data)
    if not title:
        raise ValueError("taizen record states no title")
    url = _taizen_url(data.get("siteUrl")) or SITE_URL.format(anilist_id=config.anilist_id)
    artwork = _artwork_rows(data)
    blocks = _body_blocks(data, title, artwork, config.artwork, config.stills)
    payload: dict[str, object] = {
        "title": title,
        "url": url,
        "shape": "story",
        "source_name": CREDIT,
        "media_id": config.anilist_id,
    }
    updated_at = _updated_at(data)
    if updated_at is not None:
        payload["updated_at"] = updated_at
    titles = _titles_of(data)
    if titles:
        payload["titles"] = titles
    studio = _studio_of(data)
    if studio is not None:
        payload["studio"] = studio
    colour = _colour_of(data)
    if colour is not None:
        payload["cover_color"] = colour
    image, extra = _cover_pair(data, title)
    if image is not None:
        payload["image"] = image
    if extra is not None:
        payload["image_extra_large"] = extra
    banner = _picture(data.get("bannerImage"), f"Banner of {title}", "key art")
    if banner is not None:
        payload["banner_image"] = banner
    clear_art = _picture(data.get("clearArt"), f"Character art of {title}", "illustration")
    if clear_art is not None:
        payload["clear_art"] = clear_art
    key_art = _picture(data.get("art"), f"Key art of {title}", "key art")
    if key_art is not None:
        payload["art"] = key_art
    logo = _picture(data.get("logo"), f"Title treatment of {title}", "title_card")
    if logo is not None:
        payload["logo"] = logo
    if artwork:
        payload["artwork"] = artwork
    if blocks:
        payload["body"] = blocks
    return Item(
        type="article",
        schema_version=1,
        external_id=f"taizen:{config.anilist_id}",
        title=title,
        url=url,
        published_at=None,
        payload=payload,
    )


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    clean = _config(config)
    if isinstance(clean, TypedFailure):
        return clean
    url = API_URL.format(anilist_id=clean.anilist_id)
    response = await ctx.http.get(url, headers={"Accept": "application/json"})
    if response.status_code == 403:
        return TypedFailure("refused", "http 403")
    failure = http_failure(response.status_code)
    if failure is not None:
        return failure
    try:
        document = json.loads(response.content)
    except ValueError:
        return TypedFailure("parse_error", "taizen answer is not json")
    if not isinstance(document, dict) or document.get("ok") is not True:
        return TypedFailure("parse_error", "taizen answer did not succeed")
    data = document.get("data")
    if not isinstance(data, dict):
        return TypedFailure("parse_error", "taizen answer has no record")
    adult = data.get("isAdult")
    if adult is True:
        return []
    if adult is not False:
        return TypedFailure("parse_error", "taizen record states no adult flag")
    try:
        item = _item(data, clean)
    except ValueError:
        return TypedFailure("parse_error", "taizen record is not the requested anime")
    return [] if item is None else [item]
