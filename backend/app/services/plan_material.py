"""The plan's material, and the paper it is cut for (ADR-0087, TASK-DK0342).

`compose_intent` decides: it refuses, it falls back, and it hands a plan to the adapter
that writes the edition's rows. This module is the third piece, shared by both and owned
by neither: **the day's supply as the engine's material** (`material`, with the origins
that map a plan block to the stored body), the window the paper's own sections author
(`window`), the reader's sections read from a finished plan (`reader_layout`), a plan's
records (`records`), and the page alphabet the reader keys on (`page_label`).

The split is a move, not a rewrite: `compose_intent` was 672 lines and the two fixes in
TASK-DK0342 belong in it, so the input half left rather than the ceiling rising. Nothing
here changed but its name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import timedelta
from typing import Any, cast

from app.repositories.editions import PoolCandidate, Profile

#: The block kinds the intent engine understands, from an item version's payload.
BLOCK_KINDS = frozenset({"paragraph", "heading", "quote", "list", "image"})

def body(payload: object) -> tuple[list[dict[str, Any]], list[int], int]:
    """The item's printable blocks, and where each one sits in the stored body.

    The second list is why this is not a copy of the payload: the plan's rows
    name source block indices, and a placement's text range must point into the
    *stored* body the reader receives. An index the payload does not have (`-1`)
    is a block the plan synthesised (a plate from the item's own picture).
    """
    raw = payload.get("body") if isinstance(payload, Mapping) else None
    length = len(raw) if isinstance(raw, list) else 0
    blocks: list[dict[str, Any]] = []
    origins: list[int] = []
    for index, entry in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(entry, Mapping):
            continue
        kind = str(entry.get("kind") or "")
        if kind not in BLOCK_KINDS:
            continue
        block: dict[str, Any] = {"kind": kind}
        if kind == "list":
            entries = entry.get("items")
            block["items"] = [str(one) for one in entries] if isinstance(entries, list) else []
        elif kind == "image":
            block["url"] = str(entry.get("url") or "")
            if entry.get("alt"):
                block["alt"] = str(entry["alt"])
            # A box, or nothing: the schema refuses a zero-size picture.
            if entry.get("width") and entry.get("height"):
                block["width"] = int(cast("int", entry["width"]))
                block["height"] = int(cast("int", entry["height"]))
        else:
            block["text"] = str(entry.get("text") or "")
        blocks.append(block)
        origins.append(index)
    return blocks, origins, length


def material(
    profile: Profile, pool: Sequence[PoolCandidate]
) -> tuple[dict[str, Any], dict[str, list[int]], dict[str, int]]:
    """The day's printable supply as the intent engine's material.

    `origins` maps a material item id to the stored-body index of each of its
    blocks, so a placement's range points at the text the reader will receive.

    **The items are ordered by the reading clock, newest first, then by title.** The pool's own
    order is an item uuid's (`EditionReadRepo.load_pool` orders by `i.id`), so two stories that
    tie on the clock would arrive in a different order on every compose: the plan's material rank
    would move, and the paper's page order with it. A newspaper has a reading order, and it is
    not a uuid (`TASK-DK0344`).
    """
    items: list[dict[str, Any]] = []
    origins: dict[str, list[int]] = {}
    lengths: dict[str, int] = {}
    for cand in sorted(pool, key=lambda row: (-row.ref.clock.timestamp(), row.title or "")):
        payload = cand.payload if isinstance(cand.payload, dict) else {}
        key = str(cand.ref.item_version_id)
        blocks, where, length = body(payload)
        item: dict[str, Any] = {
            "id": key,
            # The item's own id beside the version the pool holds: a pin names the ITEM, and the
            # contract resolves it to today's version and states the drift (`TASK-DK0334`).
            "item_id": str(cand.ref.item_id),
            "title": cand.title or "Untitled",
            "source": cand.ref.source_alias,
            "byline": payload.get("author") or None,
            "deck": str(payload.get("summary") or "")[:280] or None,
            "kind": kind(cand.ref.kind),
            "url": cand.url or None,
            "body": blocks,
        }
        image = payload.get("image") or payload.get("thumbnail")
        if isinstance(image, Mapping) and image.get("url"):
            box: dict[str, Any] = {"url": str(image["url"])}
            if image.get("width") and image.get("height"):
                box["width"] = int(image["width"])
                box["height"] = int(image["height"])
            item["image"] = box
        items.append({name: value for name, value in item.items() if value is not None})
        origins[key] = where
        lengths[key] = length
    return (
        {"schema": 1, "name": profile.name, "blurb": "", "sections": [], "items": items},
        origins,
        lengths,
    )


#: Item types the intent engine's material understands, by kind.
_KIND_BY_TYPE: dict[str, str] = {
    "article": "article",
    "news": "article",
    "post": "article",
    "video": "video",
    "audio": "audio",
    "podcast": "audio",
    "picture": "picture-story",
    "photo": "picture-story",
    "data": "data-report",
    "report": "data-report",
    "listing": "listing",
    "event": "listing",
    "release": "listing",
}


def kind(item_type: str | None) -> str:
    """The material kind for a stored item type. An unknown type is an article."""
    return _KIND_BY_TYPE.get((item_type or "article").lower(), "article")


#: The authored window units, in hours. An unknown unit is no window, not a guess.
_WINDOW_HOURS: dict[str, float] = {"h": 1.0, "d": 24.0, "w": 168.0}


def window(layout: Mapping[str, object]) -> timedelta | None:
    """The widest window the paper's own sections author, or none.

    The intent engine has no per-section window: it plans the whole day's paper.
    The paper's authored windows still say how old "today" is, so the widest one
    is the answer, and a paper that authors none keeps everything (its old
    behaviour) instead of inheriting a number nobody chose.
    """
    sections = layout.get("sections")
    widest = None
    for section in sections if isinstance(sections, list) else []:
        raw = section.get("window") if isinstance(section, Mapping) else None
        if not isinstance(raw, str):
            continue
        unit = raw[-1:].lower()
        number = raw[:-1]
        if unit not in _WINDOW_HOURS or not number.isdigit():
            continue
        found = timedelta(hours=int(number) * _WINDOW_HOURS[unit])
        widest = found if widest is None else max(widest, found)
    return widest


def records(plan: Mapping[str, object], key: str) -> list[Mapping[str, Any]]:
    """The plan's records under `key`, narrowed to mappings. A plan is JSON."""
    raw = plan.get(key)
    return [row for row in raw if isinstance(row, Mapping)] if isinstance(raw, list) else []


def page_label(index: int) -> str:
    """`A1`, `A2`, … `B1` past 26 pages: the page alphabet the reader keys on."""
    return f"{chr(65 + (index // 26) % 26)}{(index % 26) + 1}"


def reader_layout(profile: Profile, plan: Mapping[str, object]) -> dict[str, object]:
    """The layout the reader draws: one section per story, titled by the plan.

    The plan's unit is a story; the reader's is a section. Naming each story's
    section after the plan's own running title keeps a running head and an index
    entry honest, and it is a mapping, not a second editorial decision.
    """
    sections: list[dict[str, object]] = []
    seen: set[str] = set()
    for page in records(plan, "pages"):
        if not isinstance(page, Mapping):
            continue
        key = str(page.get("item") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        title = page.get("running_title") or page.get("section") or key
        sections.append({"key": key, "title": str(title), "span": 12, "style": "list"})
    return {"schema": 3, "name": profile.name, "sections": sections}
