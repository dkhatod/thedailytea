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
- **Is the page a cast of equals?** A page whose pieces stand at one size and none larger has no
  piece the eye enters by, however the pieces are titled and whether or not they carry stills:
  `equals` names that band. It is the other half of the owner's complaint (19 November: "the eye
  hops among several small, uneven blocks"), which the title and still rule cannot see.
- **Is the piece a compound mass?** A plate of three frames is one still to the squint, so its
  frames are one `Block` (`COMPOUND_STEMS`). The container's still mass is its frames' areas
  added, and its title is the largest any frame prints.

The run, the fill, the grid and the pacing stay in `critic.rhythm`; this module is only the
piece's own vocabulary, so a second judge can read the same pieces without copying them.
"""

from __future__ import annotations

from collections.abc import Container, Sequence
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.page_plan import Page, Primitive

from .geometry import deepest_ink

#: The kinds of piece a spread can carry. The measure's own vocabulary, not a contract's.
Kind = Literal["article", "tile", "row", "opener", "other"]

#: Roles that state a piece's title and carry its scale, largest first.
TITLE_ROLES = ("title", "heading")

#: How many times larger the entry's frame must be than a second still's before that still is
#: the cast rather than a second claim on the reader's eye (the dominance ratio, §15 rule 3).
COMPETITOR = 1 / 1.8

#: How close in area two pieces must be to read as one size: a cell and the cell beside it are
#: one size, a cell and a band are not (the owner's "uneven blocks", 19 November).
EQUAL_SHARE = 0.9

#: Roles that are furniture: they carry no piece and are not measured.
FURNITURE = ("masthead", "folio", "rule")

#: Group stems that name furniture. The running head is furniture by name rather than by role,
#: because a primitive's roles have none for it: the compositor stamps the head with a group
#: (`flow.book.RUNNING_HEAD_GROUP` is `head:page`) and the judge reads the stamp, so a head
#: never becomes a piece the measure can call dominant.
FURNITURE_GROUPS = ("head", "running-head")

#: Group stems whose primitives are the frames of one compound visual mass — an exhibit plate,
#: a film strip, a picture plate. The convention the compositor writes (published to the swarm,
#: r10): every frame carries `group_id = "<stem>:<container>"`, and a frame may add `":<n>"`
#: after it. The eye reads the whole plate as one still, so the measure does too: the frames are
#: one `Block`, never three competing tiles and never a run of one kind.
COMPOUND_STEMS = ("exhibit", "strip", "plate")

#: How many colon-separated segments name the container itself: `exhibit:<id>:<frame>` is one
#: container, `exhibit:<id>` is the same one.
COMPOUND_SEGMENTS = 2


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
    title_px: float = 0
    """The largest title size the piece prints, 0 when it prints no title (a continuation
    of a piece that opened on an earlier page)."""
    picture_px: int = 0
    """The still mass the piece prints, 0 when it prints none: the largest still's area, or a
    compound container's frames' areas added, because the eye reads a plate as one still."""
    group_id: str | None = None
    """The compound container this piece is, when it is one (`COMPOUND_STEMS`): `exhibit:<id>`.
    A frame may name its own item, but the plate is one mass and carries no item of its own."""


def blocks_of(page: Page) -> tuple[Block, ...]:
    """The pieces one page prints, in reading order.

    A compound container is a mass only when it holds a picture: the caption index a plate
    prints is words about the frames, not a frame, and merging its entries into one hull would
    make an oversized block out of lines the eye reads as text.
    """
    masses = {
        container
        for primitive in page.primitives
        if primitive.type == "picture" and (container := _compound(primitive.group_id)) is not None
    }
    buckets: dict[tuple[str, str], list[Primitive]] = {}
    pending: list[Primitive] = []
    for primitive in page.primitives:
        if _furniture(primitive):
            continue
        key = _key(primitive, masses=masses)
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


def equals(blocks: Sequence[Block], *, share: float = EQUAL_SHARE) -> tuple[Block, ...]:
    """The most pieces printed at one size, largest first: the spread's cast of equals.

    A piece is at one size with another when their areas are within ``share`` of each other, so
    the band is the largest set a reader would call the same size. A page of three boxes is a
    row; the count that makes a *cast* is `critic.rhythm`'s, because the reading is about the
    spread and this module only names the band.
    """
    band: tuple[Block, ...] = ()
    for one in blocks:
        same = tuple(
            other for other in blocks if one.area_px <= other.area_px <= one.area_px / share
        )
        if len(same) > len(band):
            band = same
    return tuple(sorted(band, key=lambda one: -one.area_px))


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


def _key(primitive: Primitive, *, masses: Container[str] | None = None) -> tuple[str, str] | None:
    """What a primitive belongs to: a compound container first, then an item, then a group.

    A compound container outranks the item on purpose: the frames of one plate name their own
    stories, but the reader sees one mass, so the plate is one piece whatever its frames say.
    Only containers in `masses` are compound: a container of words alone is not a visual mass.
    """
    compound = _compound(primitive.group_id)
    if compound is not None and (masses is None or compound in masses):
        return ("compound", compound)
    item = primitive.item_id or primitive.picture_item_id
    if item is not None:
        return ("item", item)
    if primitive.group_id is not None:
        return ("group", primitive.group_id.split(":", 1)[0])
    return None


def _compound(group_id: str | None) -> str | None:
    """The container a `group_id` names, or None when it is not a compound container."""
    if not group_id:
        return None
    parts = group_id.split(":")
    if len(parts) < COMPOUND_SEGMENTS or parts[0] not in COMPOUND_STEMS:
        return None
    return ":".join(parts[:COMPOUND_SEGMENTS])


def _block(page_n: int, key: tuple[str, str], primitives: Sequence[Primitive]) -> Block:
    """One piece: its kind, its box, its area, its largest title and its largest still."""
    left = min(one.x_px for one in primitives)
    top = min(one.y_px for one in primitives)
    right = max(one.x_px + one.w_px for one in primitives)
    bottom = deepest_ink(primitives)
    titles = [
        one.size_px or 0
        for one in primitives
        if one.role in TITLE_ROLES and one.size_px is not None
    ]
    pictures = [one.w_px * one.h_px for one in primitives if one.type == "picture"]
    compound = key[0] == "compound"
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
        picture_px=sum(pictures) if compound else max(pictures, default=0),
        group_id=key[1] if compound else None,
    )


def _kind(key: tuple[str, str], primitives: Sequence[Primitive]) -> Kind:
    """Which of the measure's five kinds this piece is."""
    if key[0] == "compound":
        return "tile" if any(one.type == "picture" for one in primitives) else "row"
    if any(one.block_index is not None for one in primitives):
        return "article"
    if key[0] == "group":
        if key[1] == "desk":
            return "opener"
        return "row" if key[1] == "rundown" else "other"
    if any(one.type == "picture" for one in primitives):
        return "tile"
    return "row"
