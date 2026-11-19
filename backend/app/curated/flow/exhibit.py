"""The exhibit: a multi-picture story or a suite, staged as one plate.

A reader of a paper meets a story's pictures as a group, not as bricks stacked down a
column. Two kinds of material earn the treatment, and both are facts, never guessed themes
(`editorial-grammar-dk0425.md` rule 4):

- **a story** the plan features, when at least three of its own pictures are still undrawn;
- **a suite**, when one desk holds three pictured items that share a creator id or a series
  id, taken in the desk's reading order.

The plate is one rectangle at the content width: an anchor frame 422 px wide on the left,
full plate height, and two 212 px detail frames stacked on the right, 12 px apart. Small
numeral badges name the three frames and the keyed index repeats their titles and lengths, so
the reader can match a detail to its story. Nothing is invented: every word comes from the
item's own facts. On the phone frame the plate linearizes: the anchor at the column's width,
then the two details side by side, then the keyed index or the story's prose.

The pictures the plate draws are recorded in the edition's registry (`pieces.src_key`), so
the body they came from never prints one of them a second time. The module chooses no sizes
and no words: the frame widths, the gutter and the badges' blocks come from the style.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import ItemFacts, Picture, has_still
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .blocks import BlockContext, Part, aspect_of, height_of, render
from .leadhead import Note, head_parts, lead_head
from .pieces import item_words, length_label, src_key

#: The three frames an exhibit draws: one anchor and two details.
FRAMES = 3

#: The width of the anchor frame at the wide frame: the plate is 646 px, so an anchor of 422
#: and two details of 212 leave one 12 px gutter (422 + 12 + 212 = 646).
ANCHOR_PX = 422
GUTTER_PX = 12

#: A frame narrower than this is a phone: the plate linearizes instead of standing as a row.
WIDE_MIN_PX = 520

#: The least and most a plate may stand: the anchor's own shape sets its height, and a very
#: tall or very wide picture is cropped to a frame a page can hold (the reader draws `cover`).
PLATE_MIN_PX = 220
PLATE_MAX_PX = 560

#: The space between a plate's two detail frames is the plate's own gutter, and the keyed
#: index stands 24 px under the plate in a register of its own.
INDEX_GAP_PX = 24


@dataclass(frozen=True)
class Exhibit:
    """What earned the treatment: its trigger, the items it prints and the pictures it draws."""

    trigger: Literal["story", "creator"]
    item_ids: tuple[str, ...]
    pictures: tuple[Picture, ...]

    @property
    def keys(self) -> tuple[str, ...]:
        """The picture addresses the plate draws, as the edition's registry names them."""
        return tuple(src_key(picture.url) for picture in self.pictures)

    def reason(self) -> Reason:
        """The structured decision the edition states for this plate."""
        return Reason(
            kind="layout",
            code="exhibit.staged",
            params={"trigger": self.trigger, "images": len(self.pictures)},
        )


def stills(item: ItemFacts, drawn: Mapping[str, object] | set[str] | None = None) -> list[Picture]:
    """The item's valid pictures, in reading order, once each, without a drawn file.

    The lead picture is the item's own and answers `has_still`; a body image is read as an
    item with that picture, so the same five facts decide it. Two addresses of one file are
    one picture (`pieces.src_key`), and a file the edition already drew is not a candidate.
    """
    known = set(drawn or ())
    found: list[Picture] = []
    if item.picture is not None and has_still(item):
        found.append(item.picture)
    for block in item.body:
        if block.kind != "image" or block.picture is None:
            continue
        probe = item.model_copy(update={"picture": block.picture})
        if has_still(probe):
            found.append(block.picture)
    out: list[Picture] = []
    seen: set[str] = set()
    for picture in found:
        key = src_key(picture.url)
        if not key or key in seen or key in known:
            continue
        seen.add(key)
        out.append(picture)
    return out


def story_exhibit(
    item: ItemFacts, drawn: Mapping[str, object] | set[str] | None = None
) -> Exhibit | None:
    """The story's plate, when it has three undrawn distinct pictures; else None."""
    pictures = stills(item, drawn)
    if len(pictures) < FRAMES:
        return None
    return Exhibit("story", (item.item_id,) * FRAMES, tuple(pictures[:FRAMES]))


def suite_exhibit(
    desk_ids: Sequence[str],
    facts: Mapping[str, ItemFacts],
    drawn: Mapping[str, object] | set[str] | None = None,
) -> Exhibit | None:
    """The first suite in one desk's reading order, or None.

    A suite is three pictured items that share a creator id or a series id. Creators are
    read first, then series, and each map is scanned in the desk's own order, so the choice
    is deterministic: the reader meets the earliest suite the desk holds.
    """
    pictured = [item_id for item_id in desk_ids if item_id in facts]
    for field in ("creator", "series"):
        groups: dict[str, list[str]] = {}
        for item_id in pictured:
            item = facts[item_id]
            key = item.creator.creator_id if field == "creator" else item.series_id
            if key:
                groups.setdefault(key, []).append(item_id)
        for ids in groups.values():
            if len(ids) < FRAMES:
                continue
            chosen: list[str] = []
            pictures: list[Picture] = []
            for item_id in ids:
                one = stills(facts[item_id], drawn)
                if not one:
                    continue
                chosen.append(item_id)
                pictures.append(one[0])
                if len(chosen) == FRAMES:
                    break
            if len(chosen) == FRAMES:
                return Exhibit("creator", tuple(chosen), tuple(pictures))
    return None


def plate(
    style: Style,
    cuts: Mapping[str, Cut],
    exhibit: Exhibit,
    width_px: int,
    *,
    top_px: int = 0,
    desk_id: str = "",
) -> tuple[list[Part], int]:
    """The plate's frames, badges and frame rules, and the height it stands.

    The wide frame draws the anchor 422 px wide at the plate's full height and the details
    212 px wide, stacked right, one 12 px gutter between them. A phone frame draws the anchor
    at the column's width, then the two details as a compact pair under it. Every picture is
    cropped to its frame by the reader (`object-fit: cover`), so no source is stretched.
    """
    anchor, details = exhibit.pictures[0], exhibit.pictures[1:]
    gutter = GUTTER_PX
    if width_px >= WIDE_MIN_PX:
        anchor_w = min(ANCHOR_PX, width_px - gutter - 1)
        detail_w = width_px - anchor_w - gutter
        anchor_h = _frame_height(style, anchor, anchor_w)
        detail_h = max((anchor_h - gutter) // 2, 1)
        plate_h = detail_h * 2 + gutter
        detail_x = anchor_w + gutter
        second_y = detail_h + gutter
        frames = (
            (anchor, anchor_w, plate_h, 0, 0),
            (details[0], detail_w, detail_h, detail_x, 0),
            (details[1], detail_w, detail_h, detail_x, second_y),
        )
    else:
        anchor_w = width_px
        anchor_h = _frame_height(style, anchor, anchor_w)
        detail_w = max((width_px - gutter) // 2, 1)
        detail_h = _frame_height(style, details[0], detail_w)
        plate_h = anchor_h + gutter + detail_h
        frames = (
            (anchor, anchor_w, anchor_h, 0, 0),
            (details[0], detail_w, detail_h, 0, anchor_h + gutter),
            (details[1], detail_w, detail_h, detail_w + gutter, anchor_h + gutter),
        )
    out: list[Part] = [
        _rule(width_px, top_px, exhibit),
        *[
            _picture_part(exhibit.item_ids[index], picture, w, h, x, y + top_px, exhibit, desk_id)
            for index, (picture, w, h, x, y) in enumerate(frames)
        ],
        *[
            badge
            for index, (_, _, _, x, y) in enumerate(frames)
            for badge in _badge(style, cuts, index + 1, x + 8, top_px + y + 8, exhibit)
        ],
        _rule(width_px, top_px + plate_h - 1, exhibit),
    ]
    return _group(out, exhibit), plate_h


def index(
    style: Style,
    cuts: Mapping[str, Cut],
    exhibit: Exhibit,
    facts: Mapping[str, ItemFacts],
    width_px: int,
    *,
    top_px: int,
    desk_id: str = "",
) -> list[Part]:
    """The keyed index under a suite's plate: each item's number, title and length.

    The register is one rule and one entry under it, so the words sit in a piece of furniture
    of their own and never between the pictures. The entry's words are the item's own facts.
    """
    out = [_rule(width_px, top_px, exhibit)]
    y = top_px + 12
    for number, item_id in enumerate(exhibit.item_ids, start=1):
        item = facts[item_id]
        words = f"[{number}] {item.title}"
        length = length_label(style, item)
        if length:
            words = f"{words} · {length}"
        parts = render(
            style,
            "exhibit-key",
            BlockContext(values={"exhibit.key": words}),
            width_px,
            cuts,
        )
        for part in parts:
            out.append(
                replace(
                    part,
                    x_px=part.x_px,
                    y_px=y + part.y_px,
                    item_id=item_id,
                    group_id=_item_group(exhibit, item_id, desk_id),
                )
            )
        y += height_of(parts) + 6
    return _group(out, exhibit)


def story_head(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    exhibit: Exhibit,
    *,
    block_name: str | None,
    width_px: int,
    gutter_px: int,
    scale: float,
    type_scale: TypeScale | None,
    mode: Literal["lead", "article"],
    feature: Feature | None = None,
    notes: Sequence[Note] = (),
) -> list[Part]:
    """The story's head: its single headline, deck and byline, then the plate under them.

    The head's own block prints the words with no picture (`picture_stated`), and the plate
    is shifted under them by the style's own section space, so the plate can never split the
    story's text and the text never stands between the pictures.
    """
    values = item_words(style, item)
    if mode == "lead":
        words, _railed = lead_head(
            style,
            cuts,
            item,
            notes,
            block_name=block_name,
            values=values,
            width_px=width_px,
            gutter_px=gutter_px,
            scale=scale,
            opener_picture=None,
            picture_stated=True,
            type_scale=type_scale,
        )
    else:
        words = head_parts(
            style,
            cuts,
            block_name,
            item,
            width_px=width_px,
            feature=feature,
            scale=scale,
            values=values,
            picture=None,
            picture_stated=True,
            type_scale=type_scale,
        )
    top = height_of(words) + style.tokens.spacing_px[2]
    frames, _height = plate(style, cuts, exhibit, width_px, top_px=top)
    return [*words, *frames]


def suite_head(
    style: Style,
    cuts: Mapping[str, Cut],
    exhibit: Exhibit,
    facts: Mapping[str, ItemFacts],
    width_px: int,
    *,
    top_px: int = 0,
    desk_id: str = "",
) -> list[Part]:
    """A suite's head: the plate and its keyed index, with no text between the pictures."""
    frames, height = plate(style, cuts, exhibit, width_px, top_px=top_px, desk_id=desk_id)
    return [
        *frames,
        *index(
            style,
            cuts,
            exhibit,
            facts,
            width_px,
            top_px=top_px + height + INDEX_GAP_PX,
            desk_id=desk_id,
        ),
    ]


def _frame_height(style: Style, picture: Picture, width_px: int) -> int:
    """A frame's height from the picture's own shape, clamped to what a page can hold."""
    across, down = (int(side) for side in aspect_of(style, picture).split(":"))
    height = round(width_px * down / max(across, 1))
    return max(PLATE_MIN_PX, min(PLATE_MAX_PX, height))


def _item_group(exhibit: Exhibit, item_id: str, desk_id: str) -> str:
    """The group a staged item's parts carry.

    A suite's frames print the desk's items, so they carry the same `rundown:desk:` group the
    desk's own row would have carried: the edition's membership record sees the item printed,
    once, on the page that shows it. A story is a feature and its page states it in `feats`.
    """
    if desk_id:
        return f"rundown:desk:{desk_id}:{item_id}"
    return f"exhibit:{exhibit.trigger}"


def _picture_part(
    item_id: str,
    picture: Picture,
    w_px: int,
    h_px: int,
    x_px: int,
    y_px: int,
    exhibit: Exhibit,
    desk_id: str,
) -> Part:
    """One frame's picture, cropped by the reader to the box the plate gives it."""
    return Part(
        type="picture",
        role="picture",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=w_px,
        height_px=h_px,
        x_px=x_px,
        y_px=y_px,
        alt=picture.label,
        src=picture.url,
        picture_item_id=item_id,
        item_id=item_id,
        group_id=_item_group(exhibit, item_id, desk_id),
    )


def _badge(
    style: Style,
    cuts: Mapping[str, Cut],
    number: int,
    x_px: int,
    y_px: int,
    exhibit: Exhibit,
) -> list[Part]:
    """The small numeral in a frame's corner: the key the index repeats."""
    parts = render(
        style,
        "exhibit-badge",
        BlockContext(values={"exhibit.badge": str(number)}),
        40,
        cuts,
    )
    return [
        replace(
            part,
            x_px=x_px + part.x_px,
            y_px=y_px + part.y_px,
            item_id=None,
            group_id=f"exhibit:{exhibit.trigger}",
        )
        for part in parts
    ]


def _rule(width_px: int, y_px: int, exhibit: Exhibit) -> Part:
    """The plate's own hairline: the frame the reader sees around the group."""
    return Part(
        type="rule",
        role="rule",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width_px,
        height_px=1,
        y_px=y_px,
        group_id=f"exhibit:{exhibit.trigger}",
    )


def _group(parts: list[Part], exhibit: Exhibit) -> list[Part]:
    """Every part of one exhibit carries its group, so the page names the plate once."""
    return [replace(part, group_id=part.group_id or f"exhibit:{exhibit.trigger}") for part in parts]
