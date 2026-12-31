"""The exhibit: a multi-picture story or a suite, staged as one plate.

A reader of a paper meets a story's pictures as a group, not as bricks stacked down a
column. Two kinds of material earn the treatment, and both are facts, never guessed themes
(rule 4):

- **a story** the plan features, when at least three of its own pictures are still undrawn;
- **a suite**, when one desk holds three pictured items that share a creator id or a series
  id, taken in the desk's reading order.

The plate is one rectangle at the content width: an anchor frame 422 px wide on the left,
full plate height, and two 212 px detail frames stacked on the right, 12 px apart. Small
numeral badges name the three frames and the keyed index repeats their titles and lengths, so
the reader can match a detail to its story. Nothing is invented: every word comes from the
item's own facts. On the phone frame the plate linearizes: the anchor at the column's width,
then the two details side by side, then the keyed index or the story's prose.

The plate's frames are recorded in the edition's registry (`pieces.src_key`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.common import Box, Reason
from app.curated.contracts.editorial import Feature, Ledger
from app.curated.contracts.facts import ItemFacts, Picture, has_still
from app.curated.contracts.page_plan import PictureRendition as PrintedRendition
from app.curated.contracts.picture_crop_rules import ExhibitRules
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_provenance import source_digest
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.shots import Ask, ask
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.contracts.type_ground import frame_share, visible_share
from app.curated.typeset import Cut

from .block_parts import BlockContext, Part
from .column_items import item_words, printed_length_of_cut, src_key
from .exhibit_shots import frame_height as shot_frame_height
from .exhibit_shots import order
from .leadhead import Note, head_parts, lead_head
from .measure.block_layout import height_of, render
from .pick_and_crop import whole_fit, whole_fit_scale
from .picture_frame import box, frame_height, matted
from .picture_frame import reason as frame_reason
from .picture_width import need_px, negotiated, rendition_reasons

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
class PlateFrame:
    """One frame on the plate: its picture, its outer box, its place, and its inner box."""

    picture: Picture
    w_px: int
    h_px: int
    x_px: int
    y_px: int
    pad: int
    inner_w: int
    inner_h: int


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
    item: ItemFacts,
    drawn: Mapping[str, object] | set[str] | None = None,
    *,
    frames: int = FRAMES,
    rows: ExhibitRules | None = None,
) -> Exhibit | None:
    """The story's plate, when it has `frames` undrawn distinct pictures; else None.

    `frames` is one for a long read (owner decision 23a): the head prints the article's first
    own picture across the frame, and the article's other pictures print down its body where
    the source set them. A plate of three would spend them all at the front, and the reader
    would meet a wall of grey on every page after it.
    """
    pictures = order(item, stills(item, drawn), rows)
    if len(pictures) < frames:
        return None
    return Exhibit("story", (item.item_id,) * frames, tuple(pictures[:frames]))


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
    max_px: int | None = None,
) -> tuple[list[Part], int]:
    """The plate's frames, badges and frame rules, and the height it stands.

    The wide frame draws the anchor 422 px wide at the plate's full height and the details
    212 px wide, stacked right, one 12 px gutter between them. A phone frame draws the anchor
    at the column's width, then the two details as a compact pair under it. Every picture is
    cropped to its frame by the reader (`object-fit: cover`), so no source is stretched.
    `max_px` is the height the page's head can give the plate: a tall head shrinks the frames
    rather than pushing ink past the folio.
    """
    anchor, details = exhibit.pictures[0], exhibit.pictures[1:]
    gutter = GUTTER_PX

    def frame_of(
        picture: Picture, width: int, height: int, x: int, y: int, b: tuple[int, int, int]
    ) -> PlateFrame:
        """One frame: its picture, its outer box, its place, and the inner box it draws."""
        return PlateFrame(picture, width, height, x, y, b[2], b[0], b[1])

    def layout(scale: float) -> tuple[tuple[PlateFrame, ...], int]:
        """The three frames at one scale of the plate's widths, and the height it stands.

        Every frame is the picture's own box plus its mat's pad (`picture_frame.box`). A plate
        that must fit `max_px` shrinks all its widths and heights by one factor, so a frame
        keeps its aspect and no picture is cropped to make the page: the picture is drawn
        smaller, never deeper-cropped (phase-1 §6). A one-frame plate is the same path with
        one box: the picture's own height, or less when the head leaves it less room.
        """
        if not details:
            # A one-frame plate (Direction5, owner decision 23a): a long read's head prints
            # the article's FIRST own picture across the frame, and its other pictures print
            # down the body. One frame takes the same measured path as three: the picture's
            # own box plus its mat, shrunk by one factor when the head leaves less room.
            anchor_w = round(width_px * scale)
            inner_w, inner_h, pad = box(style, anchor, anchor_w)
            inner_h = _shot_height(style, anchor, inner_w, inner_h)
            height = inner_h + 2 * pad
            return (PlateFrame(anchor, anchor_w, height, 0, 0, pad, inner_w, inner_h),), height
        if width_px >= WIDE_MIN_PX:
            anchor_base = min(ANCHOR_PX, width_px - gutter - 1)
            # why: the wide plate columns end level from picture heights · ADR-0121
            matted_any = any(matted(p) for p in (anchor, *details))
            if not matted_any:

                def height_at(picture: Picture, width: int) -> int:
                    inner_w, inner_h, pad = box(style, picture, width)
                    inner_h = _shot_height(style, picture, inner_w, inner_h)
                    return inner_h + 2 * pad

                detail_base = width_px - anchor_base - gutter
                left_h = height_at(anchor, anchor_base)
                right_h = sum(height_at(one, detail_base) for one in details) + gutter
                if abs(left_h - right_h) > 0.15 * max(left_h, right_h):
                    rates = [height_at(picture, 1000) / 1000 for picture in (anchor, *details)]
                    left, rights = rates[0], sum(rates[1:])
                    if left + rights > 0:
                        solved = ((width_px - gutter) * rights + gutter) / (left + rights)
                        low = max(60, round(width_px * 0.18))
                        high = width_px - gutter - low
                        anchor_base = max(low, min(high, round(solved)))
            anchor_w = round(anchor_base * scale)
            detail_w = round((width_px - anchor_base - gutter) * scale)
            anchor_inner_w, anchor_inner_h, anchor_pad = box(style, anchor, anchor_w)
            boxes = [box(style, one, detail_w) for one in details]
            anchor_inner_h = _shot_height(style, anchor, anchor_inner_w, anchor_inner_h)
            anchor_h = anchor_inner_h + 2 * anchor_pad
            heights = [
                _shot_height(style, picture, inner_w, inner_h) + 2 * pad
                for (inner_w, inner_h, pad), picture in zip(boxes, details, strict=True)
            ]
            plate_h = max(anchor_h, sum(heights) + gutter)
            detail_x = anchor_w + gutter
            second_y = heights[0] + gutter
            return (
                PlateFrame(
                    anchor, anchor_w, anchor_h, 0, 0, anchor_pad, anchor_inner_w, anchor_inner_h
                ),
                frame_of(details[0], detail_w, heights[0], detail_x, 0, boxes[0]),
                frame_of(details[1], detail_w, heights[1], detail_x, second_y, boxes[1]),
            ), plate_h
        anchor_w = round(width_px * scale)
        anchor_inner_w, anchor_inner_h, anchor_pad = box(style, anchor, anchor_w)
        detail_w = max(1, round((width_px - gutter) / 2 * scale))
        boxes = [box(style, one, detail_w) for one in details]
        anchor_inner_h = _shot_height(style, anchor, anchor_inner_w, anchor_inner_h)
        anchor_h = anchor_inner_h + 2 * anchor_pad
        heights = [
            _shot_height(style, picture, inner_w, inner_h) + 2 * pad
            for (inner_w, inner_h, pad), picture in zip(boxes, details, strict=True)
        ]
        plate_h = anchor_h + gutter + max(heights)
        return (
            PlateFrame(
                anchor, anchor_w, anchor_h, 0, 0, anchor_pad, anchor_inner_w, anchor_inner_h
            ),
            frame_of(details[0], detail_w, heights[0], 0, anchor_h + gutter, boxes[0]),
            frame_of(
                details[1], detail_w, heights[1], detail_w + gutter, anchor_h + gutter, boxes[1]
            ),
        ), plate_h

    scale = 1.0
    frames, plate_h = layout(scale)
    while max_px is not None and plate_h > max_px and scale > 0.02:
        # Rounding a frame to whole pixels can leave a pixel or two over the room; take one
        # more step so the slice never has to overrun the foot (head_split keeps a plate whole).
        scale *= max_px / plate_h * 0.999
        frames, plate_h = layout(scale)
    # The plate is one visual cell. Its badges and hairlines belong to the anchor's group,
    # not to a free-floating `exhibit:` group whose rules would span a cell without ink.
    plate_group = _item_group(exhibit, exhibit.item_ids[0], desk_id)
    out: list[Part] = [
        _rule(width_px, top_px, plate_group),
        *[
            mat
            for index, frame in enumerate(frames)
            if frame.pad
            and (
                mat := _mat_part(
                    frame.picture,
                    frame.w_px,
                    frame.h_px,
                    frame.x_px,
                    frame.y_px + top_px,
                    exhibit,
                    desk_id,
                    exhibit.item_ids[index],
                )
            )
            is not None
        ],
        *[
            _picture_part(
                exhibit.item_ids[index],
                frame.picture,
                frame.inner_w,
                frame.inner_h,
                frame.x_px + frame.pad,
                frame.y_px + frame.pad + top_px,
                exhibit,
                desk_id,
                style,
            )
            for index, frame in enumerate(frames)
        ],
        # A numeral names a frame a reader must tell from another: a plate of one picture
        # prints none (D2, ruling 6). Two or more keep their badges.
        *[
            badge
            for index, frame in enumerate(frames)
            for badge in _badge(
                style,
                cuts,
                index + 1,
                frame.x_px + 8,
                top_px + frame.y_px + 8,
                exhibit,
                plate_group,
            )
            if len(frames) > 1
        ],
        _rule(width_px, top_px + plate_h - 1, plate_group),
    ]
    return _group(out, exhibit, plate_group), plate_h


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
    ledger: Ledger | None = None,
    cut: BodyCut | None = None,
    end_block: int | None = None,
    picture_span_px: int | None = None,
) -> list[Part]:
    """The story's head: its single headline, deck and byline, then the plate under them.

    The head's own block prints the words with no picture (`picture_stated`), and the plate
    is shifted under them by the style's own section space, so the plate can never split the
    story's text and the text never stands between the pictures. The one keyed row follows the
    plate in its own register, paid from the page room this whole head may occupy.

    The byline prints the item's stated length, so it carries that item's
    `item.<id>.source` key: the head is written by `pour.head_primitives`, which names no
    item, so a number without its key could not be matched to one later
    (ADR amendment 10 §1).
    """
    values = item_words(style, item, ledger)
    # One printed-minutes number: this head states the minutes of the words under it, not
    # the source's length (owner, 30 November 2026).
    stated = printed_length_of_cut(style, cut, end_block)
    if stated is not None:
        values["item.length"] = stated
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
            picture_span_px=picture_span_px,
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
            picture_span_px=picture_span_px,
        )
    top = height_of(words) + style.tokens.spacing_px[2]
    room = _page_room_px(style, width_px)
    # A story's own headline already stands over its plate; a `[1-3]` register would
    # repeat it and give the pictures no name of their own. No key row, no key gap.
    key_gap = 0
    _, natural = plate(style, cuts, exhibit, width_px, top_px=top)
    # The wide plate pays for the register from its own height, so the head's total height
    # does not change. The linearized plate pays from its frame's room; a desk opener is added
    # to the head after this call, so reserve its allowance, then one body line plus the head's
    # below space and the pour's edge gap.
    # ponytail: a fixed opener allowance costs up to 48 px of picture on a phone without one;
    # pass the measured opener down from deskflow when that seam belongs to this lane.
    frame = _frame_of(style, width_px)
    opener_allowance = frame.line_px + style.tokens.spacing_px[2] if frame else 0
    body_allowance = (
        frame.line_px + style.tokens.spacing_px[2] + style.tokens.spacing_px[0] if frame else 0
    )
    reserve = opener_allowance + body_allowance if width_px < WIDE_MIN_PX else 0
    budget = natural - key_gap if width_px >= WIDE_MIN_PX else natural
    if room is not None:
        budget = min(budget, room - top - key_gap - reserve)
        if mode == "lead" and budget < PLATE_MIN_PX:
            # The lead's words continue first. Give the keyed plate a fresh page rather
            # than squeezing its pictures into the few pixels below those words.
            budget = min(natural, room - key_gap)
            if budget < PLATE_MIN_PX:
                # A paper never refuses over a layout: the words are the art, and a plate
                # that cannot fit a fresh page prints none (day-30 phone, 30 Nov 2026).
                return list(words)
    frames, _height = plate(style, cuts, exhibit, width_px, top_px=top, max_px=budget)
    return [*words, *frames]


def _shot_height(style: Style, picture: Picture, width_px: int, asked_px: int) -> int:
    """The height a frame takes: the frame follows the picture the plate actually prints."""
    height, _choice = shot_frame_height(style, picture, width_px, asked_px)
    whole = whole_fit(picture, Box(0, 0, width_px, height))
    return whole.box.h if whole is not None else height


def _frame_of(style: Style, width_px: int) -> Frame | None:
    """The frame the style states at this content width, when there is one."""
    return next((one for one in style.frames if one.content_px == width_px), None)


def leaves_body(style: Style, width_px: int, head: Sequence[Part]) -> bool:
    """Whether a head leaves the page room its style reserves for the first body line."""
    frame = _frame_of(style, width_px)
    if frame is None:
        return True
    room = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    allowance = frame.line_px + style.tokens.spacing_px[2] + style.tokens.spacing_px[0]
    return height_of(head) + allowance <= room


def _page_room_px(style: Style, width_px: int) -> int | None:
    """The frame's body-box height, when the style states a frame of this content width."""
    frame = _frame_of(style, width_px)
    return frame.height_px - frame.margin_top_px - frame.margin_bottom_px if frame else None


def _frame_height(style: Style, picture: Picture, width_px: int) -> int:
    """A frame's height: the picture's own aspect, never a crop past the budget (DK0471)."""
    return frame_height(style, picture, width_px)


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
    style: Style,
) -> Part:
    """One frame's picture, at the shape its fact states, with the reason the frame chose.

    A picture whose mattering words no crop of this frame keeps prints its own rectangle inside it
    (SC1b/3, ADR-0116's whole fit): the frame's spare is the page's air, stated on the scale, never
    a letterbox bar.
    """
    density = style.picture_density
    measured = picture
    picture = negotiated(picture, Box(x_px, y_px, w_px, h_px), density=density)
    scale = stated((of(picture).capacity.px_w, of(picture).capacity.px_h), (w_px, h_px))
    # A picture whose mattering words no crop of this frame keeps prints its own rectangle inside
    # it (SC1b/3, ADR-0116's whole fit): the frame's spare is the page's air, stated on the
    # scale, never a letterbox bar. One helper, three builders.
    box, scale = whole_fit_scale(picture, Box(x_px, y_px, w_px, h_px), scale)
    x_px, y_px, w_px, h_px = box
    window = frame_share(picture) if scale.fit == "whole" else visible_share(picture, box)
    need = need_px((w_px, h_px), window, density)
    frame_choice = ask(
        picture,
        Ask(aspect=w_px / max(1, h_px), prefer=tuple(style.shot_rules.prefer), fill=False),
    )
    scale = scale.model_copy(
        update={
            "reasons": (
                *scale.reasons,
                *frame_choice.reasons,
                *rendition_reasons(
                    picture,
                    PrintedRendition(
                        w_px=of(picture).capacity.px_w or 0,
                        h_px=of(picture).capacity.px_h or 0,
                        box_px=(w_px, h_px),
                        content_box=of(picture).capacity.frame,
                    ),
                    need,
                    density,
                ),
            )
        }
    )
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
        credit=picture.credit,
        picture_digest=source_digest(picture.url, measured),
        picture=picture,
        picture_item_id=item_id,
        item_id=item_id,
        picture_scale=scale,
        group_id=_item_group(exhibit, item_id, desk_id),
        finding=frame_reason(picture, w_px, h_px),
    )


def _mat_part(
    picture: Picture,
    w_px: int,
    h_px: int,
    x_px: int,
    y_px: int,
    exhibit: Exhibit,
    desk_id: str,
    item_id: str,
) -> Part | None:
    """The tint under a whole picture: only art whose marks are its meaning gets a mat."""
    if not matted(picture):
        return None
    return Part(
        type="rule",
        role="rule",
        tone="mat",
        cut="",
        size_px=0,
        line_px=0,
        w_px=w_px,
        height_px=max(1, h_px),
        x_px=x_px,
        y_px=y_px,
        group_id=_item_group(exhibit, item_id, desk_id),
    )


def _badge(
    style: Style,
    cuts: Mapping[str, Cut],
    number: int,
    x_px: int,
    y_px: int,
    exhibit: Exhibit,
    group_id: str | None = None,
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
            group_id=group_id or f"exhibit:{exhibit.trigger}",
        )
        for part in parts
    ]


def _rule(width_px: int, y_px: int, group_id: str) -> Part:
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
        group_id=group_id,
    )


def _group(parts: list[Part], exhibit: Exhibit, group_id: str | None = None) -> list[Part]:
    """Every part of one exhibit carries its group, so the page names the plate once."""
    group = group_id or f"exhibit:{exhibit.trigger}"
    return [replace(part, group_id=part.group_id or group) for part in parts]
