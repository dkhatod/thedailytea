"""Scenario model: the inputs every experiment composes.

A scenario is plain JSON so a corpus can be edited, diffed and reviewed without
touching Python. Two kinds of scenario share one schema:

- **Synthetic** scenarios live in `scenarios/` and are committed. Their sources,
  stories and art are fictional and labeled as such.
- **Private** scenarios are converted from an owner-authorized local snapshot and
  are written under an ignored directory. They never enter the repository and
  are never published.

Nothing here reads the database, the API, or the network.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .cleaning import CleanAudit, CleanPolicy

SCHEMA = 1

#: Block kinds the renderer can draw. A scenario may not invent a new one
#: silently: an unknown kind is a validation error, not a blank paragraph.
BLOCK_KINDS = frozenset({"paragraph", "heading", "quote", "list", "image"})


@dataclass(frozen=True, slots=True)
class Item:
    """One story, brief, or media entry, already normalized from the source."""

    id: str
    title: str
    source: str
    body: tuple[dict[str, Any], ...]
    deck: str | None = None
    byline: str | None = None
    #: Where the story lives, when it was ingested from the web. A held item prints as a
    #: pointer to the archive, so the link is part of the item, not a renderer detail.
    url: str | None = None
    image: str | None = None
    image_width: int | None = None
    image_height: int | None = None
    kind: str = "article"
    duration_s: int | None = None
    """A video or audio item's length in seconds. A panel tile prints it."""

    @property
    def word_count(self) -> int:
        return sum(len(str(block.get("text", "")).split()) for block in self.body)

    @property
    def aspect(self) -> float | None:
        if not self.image_width or not self.image_height:
            return None
        return self.image_width / self.image_height


@dataclass(frozen=True, slots=True)
class BlockSpec:
    key: str
    style: str
    item_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SectionSpec:
    key: str
    title: str
    style: str
    blocks: tuple[BlockSpec, ...]

    @property
    def item_ids(self) -> tuple[str, ...]:
        return tuple(item for block in self.blocks for item in block.item_ids)


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    blurb: str
    sections: tuple[SectionSpec, ...]
    items: dict[str, Item]
    origin: str = "synthetic"
    #: The body-cleaning policy this paper carries. Set by `clean_scenario`;
    #: `None` means the default policy (repeated images removed). Keeping the
    #: policy on the scenario is what lets the planner, drawing and checks agree
    #: without threading a flag through every call. A `TYPE_CHECKING` import
    #: avoids a model <-> cleaning cycle at runtime.
    cleaning: CleanPolicy | None = field(default=None, compare=False)
    #: The removals behind `cleaning`, carried forward so a second pass does not
    #: erase the audit a reviewer needs. `CleanAudit` is under TYPE_CHECKING for
    #: the same reason as `CleanPolicy`.
    cleaning_audit: CleanAudit | None = field(default=None, compare=False)

    def item(self, item_id: str) -> Item:
        try:
            return self.items[item_id]
        except KeyError as error:  # pragma: no cover - validation catches this
            raise KeyError(f"scenario {self.name!r} has no item {item_id!r}") from error

    def all_item_ids(self) -> list[str]:
        """Every item the sections name, in reading order, without duplicates."""
        seen: dict[str, None] = {}
        for section in self.sections:
            for item_id in section.item_ids:
                seen.setdefault(item_id, None)
        return list(seen)

    @property
    def source_count(self) -> int:
        return len({self.item(item_id).source for item_id in self.all_item_ids()})


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        raise ValueError(f"{where}: missing {key!r}")
    return mapping[key]


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected a non-empty string")
    return value


def _int_or_none(value: Any, where: str) -> int | None:
    if value is None:
        return None
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"{where}: expected a positive integer")
    return value


def parse_links(raw: Any) -> list[dict[str, Any]]:
    """A block's link evidence, or an empty list when it carries none.

    The evidence is the plugin's record, kept as captured: `href` is the target
    verbatim (no query string stripped, nothing normalised), `text` is the anchor it
    wrapped, `standalone` says the block was nothing but the link, and `at` is the
    anchor's offset in the block's text where the payload recorded one. A record
    without a target says nothing, so it is dropped rather than carried as an empty
    link (ADR-0010 amendment 01).
    """
    if not isinstance(raw, list):
        return []
    links: list[dict[str, Any]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        href = entry.get("href")
        if not isinstance(href, str) or not href:
            continue
        link: dict[str, Any] = {
            "text": str(entry.get("text") or ""),
            "href": href,
            "standalone": bool(entry.get("standalone")),
        }
        at = entry.get("at")
        if isinstance(at, int) and not isinstance(at, bool):
            link["at"] = at
        links.append(link)
    return links


def _block(raw: Any, where: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: a body block must be an object")
    kind = _require(raw, "kind", where)
    if kind not in BLOCK_KINDS:
        raise ValueError(f"{where}: unknown block kind {kind!r}")
    if kind == "list":
        entries = raw.get("items")
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"{where}: a list block needs a non-empty items array")
        block: dict[str, Any] = {"kind": "list", "items": [str(entry) for entry in entries]}
        links = parse_links(raw.get("links"))
        if links:
            block["links"] = links
        return block
    if kind == "image":
        return {
            "kind": "image",
            "url": _text(raw.get("url"), where),
            "alt": str(raw.get("alt") or ""),
            "width": _int_or_none(raw.get("width"), where),
            "height": _int_or_none(raw.get("height"), where),
            "caption": str(raw.get("caption") or ""),
        }
    block: dict[str, Any] = {"kind": kind, "text": _text(raw.get("text"), where)}
    if kind == "heading":
        block["level"] = int(raw.get("level") or 2)
    # The target a sentence carries travels with it: a renderer may print it, and the
    # paper's decisions may read it, without the payload being re-read from the database.
    links = parse_links(raw.get("links"))
    if links:
        block["links"] = links
    return block


def _item(raw: Any, where: str) -> Item:
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: an item must be an object")
    image = raw.get("image")
    image_url = image_width = image_height = None
    if image is not None:
        if not isinstance(image, dict):
            raise ValueError(f"{where}: image must be an object")
        image_url = _text(_require(image, "url", where), where)
        image_width = _int_or_none(image.get("width"), where)
        image_height = _int_or_none(image.get("height"), where)
    body = _require(raw, "body", where)
    if not isinstance(body, list) or not body:
        raise ValueError(f"{where}: body must be a non-empty array")
    return Item(
        id=_text(_require(raw, "id", where), where),
        title=_text(_require(raw, "title", where), where),
        source=_text(_require(raw, "source", where), where),
        body=tuple(_block(entry, f"{where} body[{index}]") for index, entry in enumerate(body)),
        deck=str(raw["deck"]) if raw.get("deck") else None,
        byline=str(raw["byline"]) if raw.get("byline") else None,
        url=str(raw["url"]) if raw.get("url") else None,
        image=image_url,
        image_width=image_width,
        image_height=image_height,
        kind=str(raw.get("kind") or "article"),
        duration_s=_int_or_none(raw.get("duration_s"), where),
    )


def scenario_from_dict(raw: Any, *, origin: str) -> Scenario:
    """Validate one scenario document. A malformed corpus fails loudly."""
    if not isinstance(raw, dict):
        raise ValueError("scenario: expected an object")
    schema = raw.get("schema", SCHEMA)
    if schema != SCHEMA:
        raise ValueError(f"scenario: unsupported schema {schema!r}")
    items_raw = _require(raw, "items", "scenario")
    if not isinstance(items_raw, list) or not items_raw:
        raise ValueError("scenario: items must be a non-empty array")
    items: dict[str, Item] = {}
    for index, entry in enumerate(items_raw):
        item = _item(entry, f"items[{index}]")
        if item.id in items:
            raise ValueError(f"items[{index}]: duplicate item id {item.id!r}")
        items[item.id] = item
    sections_raw = _require(raw, "sections", "scenario")
    if not isinstance(sections_raw, list) or not sections_raw:
        raise ValueError("scenario: sections must be a non-empty array")
    sections: list[SectionSpec] = []
    for index, entry in enumerate(sections_raw):
        where = f"sections[{index}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{where}: expected an object")
        blocks_raw = _require(entry, "blocks", where)
        if not isinstance(blocks_raw, list) or not blocks_raw:
            raise ValueError(f"{where}: blocks must be a non-empty array")
        blocks: list[BlockSpec] = []
        for block_index, block_raw in enumerate(blocks_raw):
            block_where = f"{where}.blocks[{block_index}]"
            if not isinstance(block_raw, dict):
                raise ValueError(f"{block_where}: expected an object")
            ids = block_raw.get("items")
            if not isinstance(ids, list) or not ids:
                raise ValueError(f"{block_where}: items must be a non-empty array")
            for item_id in ids:
                if item_id not in items:
                    # A scenario that names an item it does not carry is a
                    # broken corpus, not a composition result.
                    raise ValueError(f"{block_where}: unknown item {item_id!r}")
            blocks.append(
                BlockSpec(
                    key=_text(_require(block_raw, "key", block_where), block_where),
                    style=str(block_raw.get("style") or "story"),
                    item_ids=tuple(str(item_id) for item_id in ids),
                )
            )
        sections.append(
            SectionSpec(
                key=_text(_require(entry, "key", where), where),
                title=_text(_require(entry, "title", where), where),
                style=str(entry.get("style") or "story"),
                blocks=tuple(blocks),
            )
        )
    named = {item_id for section in sections for item_id in section.item_ids}
    unused = sorted(set(items) - named)
    if unused:
        raise ValueError(f"scenario: items are never placed by a section: {unused}")
    return Scenario(
        name=_text(_require(raw, "name", "scenario"), "scenario"),
        blurb=str(raw.get("blurb") or ""),
        sections=tuple(sections),
        items=items,
        origin=origin,
    )


def load_scenario(path: Path) -> Scenario:
    """Read a scenario file, keeping the origin it declares.

    A frozen file can be named anything, so a private run must not depend on the
    word "private" surviving in its path: the file says what it is. Older files
    (and the shipped scenarios) declare nothing, and the name is the fallback.
    """
    raw = json.loads(path.read_text())
    origin = str(raw.get("origin") or ("private" if "private" in path.name else "synthetic"))
    return scenario_from_dict(raw, origin=origin)


def scenario_from_private_snapshot(path: Path, group_size: int = 4) -> Scenario:
    """Convert an authorized local item snapshot into a scenario.

    The snapshot carries items but no section structure. Handing ten stories to
    one block would make the production solver refuse the whole paper on its page
    limit, which says nothing about layout, so the converter groups items into
    sections of at most `group_size` and says so. That grouping is a conversion
    choice, not an editorial one: the gallery labels the scenario private.

    The snapshot is read; only counts are printed. Story content stays on this
    machine and the generated scenario is written to an ignored directory by the
    caller, never to `scenarios/`.
    """
    snapshot = json.loads(path.read_text())
    items: list[dict[str, Any]] = []
    for entry in snapshot["items"]:
        payload = entry.get("payload") or {}
        image = payload.get("image") or {}
        width = image.get("width") if isinstance(image, dict) else None
        height = image.get("height") if isinstance(image, dict) else None
        items.append(
            {
                "id": entry["id"],
                "title": entry["title"],
                "source": entry["source"],
                "deck": payload.get("summary"),
                "byline": payload.get("author"),
                "image": (
                    {"url": image["url"], "width": width, "height": height}
                    if isinstance(image, dict) and image.get("url")
                    else None
                ),
                "body": entry["body"],
            }
        )
    ids = [entry["id"] for entry in items]
    groups = [ids[index : index + group_size] for index in range(0, len(ids), group_size)]
    return scenario_from_dict(
        {
            "schema": SCHEMA,
            "name": "private-snapshot",
            "blurb": (
                "Owner-authorized local items; never published. The snapshot carries no "
                f"section structure, so it is grouped into sections of {group_size}."
            ),
            "items": items,
            "sections": [
                {
                    "key": f"group-{number}",
                    "title": f"Group {number}",
                    "style": "story",
                    "blocks": [{"key": "stories", "style": "story", "items": group}],
                }
                for number, group in enumerate(groups, start=1)
            ],
        },
        origin="private",
    )
