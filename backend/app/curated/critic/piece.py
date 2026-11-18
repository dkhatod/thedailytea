"""What a piece is, and where a reader's eye enters a spread (plan §15).

The rhythm measure reads page plans, and a page plan is `Primitive`s: positioned text, rules and
pictures. This module turns them into the **pieces** a reader sees — one item on one page, or one
named group with no item (a desk opener, an unnamed rundown list) — and answers the two questions
the measure asks about them:

- **Where does the eye enter?** The *entry* is the piece carrying the spread's largest still,
  else its largest block. The squint reads a still as one mass and prose as texture
  (`docs/curated-edition-design.md` §15, "Known limits"), so a picture outranks a paragraph of
  twice its area, and the entry is what a reader looks at first.
- **Does a rival claim it?** A second still at ``COMPETITOR`` of the entry's frame, or a lesser
  piece set larger than the entry's title, is a second place to start. The owner read the live
  day's pp. 5-6 and said "my eyes are darting everywhere with no clear idea what I should see
  first" (18 November): that is this flag, and `critic.rhythm` states it and ranks it.

The run, the fill, the grid and the pacing stay in `critic.rhythm`; this module is only the
piece's own vocabulary, so a second judge can read the same pieces without copying them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.page_plan import Page, Primitive

#: The kinds of piece a spread can carry. The measure's own vocabulary, not a contract's.
Kind = Literal["article", "tile", "row", "opener", "other"]

#: Roles that state a piece's title and carry its scale, largest first.
TITLE_ROLES = ("title", "heading")

#: How many times larger the entry's frame must be than a second still's before that still is
#: the cast rather than a second claim on the reader's eye (the dominance ratio, §15 rule 3).
COMPETITOR = 1 / 1.8

#: Roles that are furniture: they carry no piece and are not measured.
FURNITURE = ("masthead", "folio", "rule")

#: Group stems that name furniture. The running head is furniture by name rather than by role,
#: because a primitive's roles have none for it: the compositor stamps the head with a group
#: (`flow.book.RUNNING_HEAD_GROUP` is `head:page`) and the judge reads the stamp, so a head
#: never becomes a piece the measure can call dominant.
FURNITURE_GROUPS = ("head", "running-head")


@dataclass(frozen=True)
class Block:
    """One piece printed on a spread, with the page and the box a screenshot can compare."""

    kind: Kind
    page_n: int
    area_px: int
    x_px: int
    y_px: int
    w_px: int
    h_px: int
    item_id: str | None = None
    credit_y: int | None = None
    title_px: int = 0
    """The largest title size the piece prints, 0 when it prints no title (a continuation
    of a piece that opened on an earlier page)."""
    picture_px: int = 0
    """The area of the largest still the piece prints, 0 when it prints none."""


def blocks_of(page: Page) -> tuple[Block, ...]:
    """The pieces one page prints, in reading order."""
    buckets: dict[tuple[str, str], list[Primitive]] = {}
    pending: list[Primitive] = []
    for primitive in page.primitives:
        if _furniture(primitive):
            continue
        key = _key(primitive)
        if key is None:
            pending.append(primitive)
            continue
        bucket = buckets.setdefault(key, [])
        bucket.extend(pending)
        pending = []
        bucket.append(primitive)
    if pending:
        if buckets:
            next(iter(reversed(list(buckets.values())))).extend(pending)
        else:
            buckets[("loose", page.section or "page")] = pending
    return tuple(_block(page.n, key, primitives) for key, primitives in buckets.items())


def entry_of(blocks: Sequence[Block]) -> Block | None:
    """The piece the eye enters the spread by: the largest still, else the largest block.

    A spread with no piece has no entry; a spread of one piece enters at that piece.
    """
    pictured = [one for one in blocks if one.picture_px]
    if pictured:
        return max(pictured, key=lambda one: one.picture_px)
    return max(blocks, key=lambda one: one.area_px) if blocks else None


def contested(blocks: Sequence[Block]) -> bool:
    """Whether a rival piece claims the spread's entry, so the reader has two places to start.

    A lesser piece set larger than the entry's title, or a rival still at ``COMPETITOR`` of the
    entry's frame, is a second claim on the same attention. A piece that prints no title or no
    still claims nothing, so a page that continues a piece which opened earlier never counts
    against the spread.
    """
    entry = entry_of(blocks)
    if entry is None:
        return False
    others = [one for one in blocks if one is not entry]
    if entry.title_px and max((one.title_px for one in others), default=0) > entry.title_px:
        return True
    return bool(
        entry.picture_px
        and max((one.picture_px for one in others), default=0) >= COMPETITOR * entry.picture_px
    )


def _furniture(primitive: Primitive) -> bool:
    """A masthead, a folio, a rule or the running head carries no piece of the edition."""
    return (
        primitive.item_id is None
        and primitive.picture_item_id is None
        and (primitive.role in FURNITURE or _stem(primitive.group_id) in FURNITURE_GROUPS)
    )


def _stem(group_id: str | None) -> str:
    """A group id's stem: `head:2` is a running head, `desk:news` a desk."""
    return group_id.split(":", 1)[0] if group_id else ""


def _key(primitive: Primitive) -> tuple[str, str] | None:
    """What a primitive belongs to: an item first, then a named group, else nothing yet."""
    item = primitive.item_id or primitive.picture_item_id
    if item is not None:
        return ("item", item)
    if primitive.group_id is not None:
        return ("group", primitive.group_id.split(":", 1)[0])
    return None


def _block(page_n: int, key: tuple[str, str], primitives: Sequence[Primitive]) -> Block:
    """One piece: its kind, its box, its area, its largest title and its largest still."""
    left = min(one.x_px for one in primitives)
    top = min(one.y_px for one in primitives)
    right = max(one.x_px + one.w_px for one in primitives)
    bottom = max(one.y_px + one.h_px for one in primitives)
    titles = [
        one.size_px or 0
        for one in primitives
        if one.role in TITLE_ROLES and one.size_px is not None
    ]
    pictures = [one.w_px * one.h_px for one in primitives if one.type == "picture"]
    return Block(
        kind=_kind(key, primitives),
        page_n=page_n,
        area_px=(right - left) * (bottom - top),
        x_px=left,
        y_px=top,
        w_px=right - left,
        h_px=bottom - top,
        item_id=key[1] if key[0] == "item" else None,
        credit_y=next((one.y_px for one in primitives if one.role == "credit"), None),
        title_px=max(titles, default=0),
        picture_px=max(pictures, default=0),
    )


def _kind(key: tuple[str, str], primitives: Sequence[Primitive]) -> Kind:
    """Which of the measure's five kinds this piece is."""
    if any(one.block_index is not None for one in primitives):
        return "article"
    if key[0] == "group":
        if key[1] == "desk":
            return "opener"
        return "row" if key[1] == "rundown" else "other"
    if any(one.type == "picture" for one in primitives):
        return "tile"
    return "row"
