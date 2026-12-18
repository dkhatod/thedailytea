"""The moves that close a short page: sharing gaps and growing a head's picture.

Page kit §7.5 lists five moves, and `flow.js`'s `place()` makes two of them while a page is
being filled: step 1 spreads the room a column leaves between its gaps (§7.1's spacing stays
recognisable, §8's one exception), and step 2 spends the room a finished page leaves on the
picture in its head ("fluff up an album cover … make artistic statements with the space we
have", the owner). Both are arithmetic over a page the pour holds, so they live here and the
pour keeps the page.

This module chooses no number: the six pixels a gap may take, the 12 px a growing picture
leaves at the foot and the picture kind's growth all come from the style and from the block
that drew the picture.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import FitCode
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_scale import scale_of
from app.curated.contracts.style import Style

from ..columns import Item

#: The 12 px `flow.js` leaves at the foot of a page whose picture grows (`grow(slack - 12)`).
FOOT_KEEP_PX = 12

#: The most a picture's width steps down by while the page tests whether it still fits.
WIDTH_STEP_PX = 4


def fit_words(
    render: Callable[[str], Item], text: str, fits: Callable[[Item], bool], *, ellipsis: str = "…"
) -> Item:
    """Set the most words that fit, then mark the cut (one rule for every ellipsis).

    `render` draws one candidate at the page's measure; `fits` is the caller's own line or
    width ceiling. Both the grid tile and a story member use this, so they cannot drift.
    """
    words = text.split()
    for count in range(len(words), 0, -1):
        written = text if count == len(words) else " ".join([*words[:count], ellipsis])
        item = render(written)
        if fits(item):
            return item
    return render(ellipsis)


def share_px(style: Style) -> int:
    """The most step 1 adds to one gap: the style's own move parameters (page kit §7.5)."""
    for move in style.fit.moves:
        if move.step == 1:
            return int(move.params.get("gap_px", 6))  # type: ignore[arg-type]
    return 6


def share_gaps(
    column: Sequence[Item], room_px: int, most_px: int, column_n: int
) -> tuple[tuple[Item, ...], FitCode | None]:
    """§7.5 step 1: a column shorter than the page spreads the rest between its gaps.

    `flow.js`'s `pushCols` limit: the share is the room the column leaves over what its gaps
    could take, so a nearly full page grows a gap a pixel or two and a page with room to spare
    grows each gap six. A column that fills its room keeps the gaps the style gave it.
    """
    gaps = [item for item in column if item.kind == "gap"]
    used = sum(item.height_px for item in column)
    capacity = most_px * len(gaps)
    if not gaps or capacity <= 0 or room_px <= used:
        return tuple(column), None
    share = min(1.0, (room_px - used) / capacity)
    added = int(most_px * share)
    if added <= 0:
        return tuple(column), None
    shared = tuple(
        replace(item, height_px=item.height_px + added) if item.kind == "gap" else item
        for item in column
    )
    return shared, FitCode(
        step=1,
        code="fit.share_gaps",
        params={"column": column_n, "shared_px": added * len(gaps), "gaps": len(gaps)},
    )


@dataclass(frozen=True)
class Growable:
    """A head's picture that may take the room its page leaves (§7.5 step 2).

    The indices are the page's: where the picture stands, and the run of primitives that make
    its head, so what prints under the head moves down and what stands beside the picture does
    not. `top_px` is the picture's top on the page; its height and width are the drawn box.
    """

    picture: int
    head_from: int
    head_to: int
    top_px: int
    width_px: int
    height_px: int
    grow_to_px: int


def grow(
    primitives: Sequence[Primitive],
    head: Growable,
    *,
    bottom_px: int,
    line_px: int,
) -> tuple[list[Primitive], int, FitCode | None]:
    """§7.5 step 2: the page's head picture takes the room the page leaves.

    `flow.js`'s `close()`: when the page is more than a line short, the picture grows, keeps
    its aspect, stops at its ceiling and leaves 12 px at the foot; what stands under the head
    moves down by what it took. Returns the page's primitives, the room it took, and the move
    it made (None when the page is too full or the picture is already at its ceiling).
    """
    deepest = max((p.y_px + p.h_px for p in primitives), default=head.top_px)
    slack = bottom_px - deepest
    if slack <= line_px:
        return list(primitives), 0, None
    extra = slack - FOOT_KEEP_PX
    if extra <= 0:
        return list(primitives), 0, None
    ratio = head.height_px / head.width_px
    width = min(head.grow_to_px, head.width_px + int(extra / ratio))
    beside = max(
        (
            p.y_px + p.h_px
            for index, p in enumerate(primitives)
            if head.head_from <= index < head.head_to and index != head.picture
        ),
        default=head.top_px,
    )
    deepest_head = _deepest_between(primitives, head)
    while width > head.width_px:
        height = round(width * ratio)
        grown = max(beside, head.top_px + height) - deepest_head
        if grown <= extra:
            return _grown(primitives, head, width, height, grown)
        width -= WIDTH_STEP_PX
    return list(primitives), 0, None


def _grown(
    primitives: Sequence[Primitive], head: Growable, width: int, height: int, grown: int
) -> tuple[list[Primitive], int, FitCode]:
    """Draw the picture wider and move what stands under its head down by what it took."""
    out = list(primitives)
    picture = out[head.picture]
    changes: dict[str, object] = {"w_px": width, "h_px": height}
    if picture.picture_scale is not None and picture.picture_scale.native_px is not None:
        changes["picture_scale"] = picture.picture_scale.model_copy(
            update={
                "factor": round(
                    scale_of(
                        (width, height),
                        picture.picture_scale.native_px,
                        picture.picture_scale.fit,
                    ),
                    4,
                )
            }
        )
    out[head.picture] = picture.model_copy(update=changes)
    if grown:
        for index in range(head.head_to, len(out)):
            moved = out[index]
            out[index] = moved.model_copy(update={"y_px": moved.y_px + grown})
    return (
        out,
        grown,
        FitCode(
            step=2,
            code="fit.grow_picture_in_head",
            params={"grown_px": grown, "width_px": width},
        ),
    )


def _deepest_between(primitives: Sequence[Primitive], head: Growable) -> int:
    """The deepest bottom the head's own primitives reach, before the picture grows."""
    return max(
        (
            p.y_px + p.h_px
            for index, p in enumerate(primitives)
            if head.head_from <= index < head.head_to
        ),
        default=head.top_px + head.height_px,
    )
