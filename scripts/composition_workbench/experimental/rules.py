"""The rules a page must obey and the preferences that rank the pages that do.

Constraints come first: a page must place the next unit of material, must fit its
own regions, must not strand a subheading, and must not end far short of the foot
while material remains. Preferences choose among the pages that pass.

The rules live here, not in the planner, so the search and the showcase ask the
same question and get the same answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..model import Item
from . import kinds
from .devices import BAND_ROWS, DEVICES, Draft, PageState
from .measure import Measure

SOFT_BOTTOM = 4
"""Rows a page may leave empty at the foot, per the page contract."""

HARD_FLOOR = 4
"""A quarter of a page. Short of this, a page is refused, not merely scored."""


class Refused(Exception):
    """The planner declined the material instead of printing a broken page."""

    def __init__(self, reason: str, page: int) -> None:
        super().__init__(reason)
        self.reason = reason
        self.page = page


@dataclass(frozen=True, slots=True)
class Weights:
    """What the planner prefers among valid pages. Not a measure of quality.

    Exposed so a look can be curated without editing the planner. A weight is a
    hypothesis about composition, and the showcase is where hypotheses are shown
    side by side.
    """

    variety: int = 60
    extra_item: int = 14
    crowd: int = 20
    unfinished: int = 2
    leftovers: int = 18
    opening: int = 30
    bands: int = 12
    picture: int = 26
    close: int = 24
    role_change: int = 44
    """What a page is worth when it earns a different role from the page before."""
    role_repeat: int = 200
    """What a page loses when it repeats the previous page's role. An edition of
    quiet continuations is honest but monotonous; the composer should pay for it."""
    panel: int = 60
    """What a page given to a panel is worth. Media is not a story set in columns:
    the panel is the treatment, and a look can weight it up or down."""
    fallback_penalty: int = 400
    look_narrow: int = 120
    """What a page costs when it prints a device the look did not name, because the
    look named no device that could print this kind. Curation still wins when it
    can print: the widened page is offered, not imposed."""
    event: int = 16
    """What a page with a typographic event is worth. An event is an editorial
    choice, so it must beat the few rows it costs — but not a whole story."""
    page: int = 55
    """What one more page costs a whole edition. High enough that the search
    prefers a fuller page over a tidier one."""


FIELDS: tuple[str, ...] = tuple(Weights.__dataclass_fields__)
"""Every weight, so a designer can lay its stance over an artist's numbers."""


def _leftovers(m: Measure, draft: Draft) -> int:
    """Stories this page leaves with a single block still to print."""
    count = 0
    for part in draft.stories:
        body = len(m.scenario.item(part.item_id).body)
        if body - part.start <= 1:
            count += 1
    return count


def could_fill(m: Measure, state: PageState, draft: Draft) -> bool:
    """Could any block still queued have fitted the room this page left?

    Asked of every remaining story, at the measure its next block would take. A page
    that could have printed more and did not is a page the composer got wrong; a page
    whose next block needs more rows than are free is a page the material made.
    """
    free = m.capacity_for(state.number) - draft.used
    if free <= 0:
        return False
    for part in draft.stories:
        item = m.scenario.item(part.item_id)
        if part.start >= len(item.body):
            continue
        rows = m.rows(
            item,
            12,
            part.role,
            part.start,
            plate=part.part == 1,
            step="story" if part.part > 1 else "feature",
        )
        if rows and rows[0] <= free:
            return True
    return False


def facts(m: Measure, state: PageState, draft: Draft) -> dict[str, Any]:
    capacity = m.capacity_for(state.number)
    head = state.head
    # Which entry points may share a page. A continuation at the top may start a
    # *subordinate* new story at its foot: that is the move a paper makes to fill a
    # page, and the hierarchy is what keeps the two from competing. A continuation
    # under a new story is still refused, and so is a new story at the foot that
    # prints at the size of the copy above it.
    new_starts = [r for r in draft.regions if r.role in {"story", "lead"}]
    lower_continuations = [
        region
        for region in draft.regions
        if region.role == "continuation"
        and new_starts
        and head is not None
        and region.part.item_id != head.item_id
        and region.row > min(r.row for r in new_starts)
    ]
    return {
        "used": draft.used,
        "capacity": capacity,
        "items": len(draft.items),
        "briefs": sum(1 for region in draft.regions if region.role == "brief"),
        "short": (capacity - draft.used)
        if capacity - draft.used > capacity // HARD_FLOOR
        else None,
        "unfinished": len(draft.stories),
        "leftovers": _leftovers(m, draft),
        "lower_continuations": len(lower_continuations),
        "left": not draft.stories and not draft.briefs,
    }


def valid(m: Measure, state: PageState, draft: Draft) -> str | None:
    """Why this draft may not print, or `None` when it may."""
    page = facts(m, state, draft)
    if not draft.regions:
        return "no regions"
    if page["used"] > page["capacity"]:
        return "does not fit the page"
    if state.head is not None and state.head.item_id not in draft.items:
        return "leaves the next story unprinted"
    # A page may end short only when it has printed everything there is. Leftover
    # briefs count as material: a bar of two is short because the chapter is over,
    # not because the device wasted the page.
    short = page["used"] < page["capacity"] - page["capacity"] // HARD_FLOOR
    if short and not page["left"] and could_fill(m, state, draft):
        return "ends far short with material remaining"
    # Otherwise the page ends short because the next block needs more rows than are
    # free. That is the material's doing, and the page records it (owner's decision).
    if page["lower_continuations"]:
        return "puts a continuation under a new story"
    return None


def kind_allows(m: Measure, state: PageState, device: str) -> bool:
    """The head story's kind decides which devices may print the page."""
    if not state.stories:
        return True
    return kinds.allows_device(m.scenario.item(state.stories[0].item_id), device)


def score(page: dict[str, Any], device: str, previous: str | None, weights: Weights) -> int:
    """What this page is worth. Higher is better. Not a measure of taste."""
    value = page["used"]
    # Two stories on a page is a spread; four is a crowd.
    if page["items"] >= 2:
        value += weights.extra_item
    value -= max(0, page["items"] - 3) * weights.crowd
    value -= page["unfinished"] * weights.unfinished
    value -= page["leftovers"] * weights.leftovers
    if device == previous:
        # A paper that repeats one arrangement page after page is the failure the
        # owner named. Another valid device almost always beats a repeat.
        value -= weights.variety
    if device == "opening-pair":
        value += weights.opening
    if device == "stacked-bands":
        value += weights.bands
    if device == "quiet-close":
        value += weights.close
    if device in {"media-panel", "picture-panel", "chart-panel"}:
        value += weights.panel
    if device == "photo-band":
        value += weights.panel // 2
    if device == "picture-column":
        # The device only exists when the material has a picture to print, so the
        # bonus cannot fire on an empty column.
        value += weights.picture
    return value


def drafted(
    m: Measure, state: PageState, name: str | None = None, ignore_look: bool = False
) -> list[Draft]:
    """Every draft this look and kind allow on this page state.

    `ignore_look` drops the look's device filter and keeps the kind's. A look
    curates weights, colour and tempo; it does not get to make a kind of material
    unprintable. A tabloid that never names the media panel would otherwise hand a
    lone video to the last-resort page, which is a curation mistake printed as a
    paper-wide fallback.
    """
    return [
        draft
        for draft in (device.compose(m, state) for device in DEVICES)
        if draft is not None
        and (name is None or draft.device != name)
        and (ignore_look or draft.device in m.look.devices)
        and kind_allows(m, state, draft.device)
    ]


def briefs_left(draft: Draft) -> tuple[Item, ...]:
    return draft.briefs


__all__ = [
    "BAND_ROWS",
    "HARD_FLOOR",
    "SOFT_BOTTOM",
    "Refused",
    "Weights",
    "drafted",
    "facts",
    "kind_allows",
    "score",
    "valid",
]
