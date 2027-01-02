"""A contact sheet: a wall's frames, laid in justified rows that fill the page.

One procedure, and no shape in code: the frames arrive as shapes (each picture's envelope
aspect) and the weights decide the order and how many frames a row asks for. Every candidate
number-per-row is laid out and one wins, so the same material always gives the same sheet on both
frames of a night.

**Three things the sheet decides, and why.**

1. **The first row may hold fewer frames than the rest** (`lead`). The frames are ordered heaviest
   first, so a first row of one is the desk's most important screen at the full measure. Every lead
   from one frame to a full row is tried; the winner is chosen by the comparison below.
2. **The frames a full row cannot hold print in one band at the page's foot** (`band_px`), at the
   height the room left, capped by the height at which that row still fits the measure. A page
   never stretches two frames across the width to make a last row meet the margin: that reads as
   a pair the page did not mean.
3. **The comparison.** A layout must seat every screen; then the desk's own `size_floor` decides how
   far the least screen may sit below the most (`wall/WallSpec.size_floor`: 0.4 means the smallest
   screen is at least four tenths of the tallest). Among the layouts that keep the floor, the one
   whose biggest screen is tallest wins — *dominance is what the floor allows* — then the one that
   seats more screens, then the one whose smallest screen is larger, so the same material never
   prints as postage stamps when it could print bigger.

A screen is a picture with its words **under** it, never over it: the caption takes the foot of the
cell on the page's own ground, and the still's own burned-in lettering is never covered.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import TypedDict


class _Plan(TypedDict):
    row: list[int]
    desired: int
    min_h: int
    caption: int
    columns: dict[int, tuple[int, int]]


def _sheet(
    order: Sequence[int],
    aspects: Sequence[float],
    caps: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    hold: int,
    least_px: int,
    caption_px: int,
    row_floor_share: float,
    lead: int = 0,
    portrait_floor_px: int = 0,
    caption_for: Callable[[int, int], int] | None = None,
    row_cap: int | None = None,
    scale_to_fit: bool = False,
) -> tuple[list[tuple[int, int, int, int] | None], int, int]:
    """One candidate sheet: `lead` frames in its first row, then `hold` a row, full rows only.

    A row justifies to the measure: its frames' heights are the measure divided by the sum of
    their own aspects, capped by the smallest copy in the row. A row the box cannot hold, or one
    whose frames would print narrower than `least_px` or shorter than `row_floor_share` of what
    the row asked for, is not laid: its frames print in the band at the foot.

    A measured sheet (`caption_for` stated) keeps each row's full column widths for its captions
    and pictures, measures the row's caption height from the titles it carries, and, when a band
    below must be kept, scales the seated rows down together within the readable floor rather
    than dropping a frame to a sliver.
    """
    x, y, width, height = box
    frames: list[tuple[int, int, int, int] | None] = [None for _one in aspects]
    rows: list[list[int]] = []
    if lead:
        rows.append(list(order[:lead]))
    rest = order[lead:] if lead else list(order)
    rows.extend(list(rest[at : at + hold]) for at in range(0, len(rest), hold))
    full = [lead, *(hold for _one in rows[1:])] if lead else [hold for _one in rows]
    rows = [row for row, want in zip(rows, full, strict=True) if len(row) == want]
    if caption_for is None:
        top = y
        count = 0
        for row in rows:
            room = height - (top - y)
            total = sum(aspects[one] for one in row)
            wanted = width / max(1e-6, total)
            cap = min(caps[one] for one in row)
            picture_h = max(1, round(min(wanted, cap)))
            if room < picture_h + caption_px:
                picture_h = max(1, min(round(room) - caption_px, round(cap)))
                if (
                    room < caption_px + 24
                    or picture_h * max(aspects[one] for one in row) < least_px
                ):
                    break
                if picture_h < min(wanted, cap) * row_floor_share:
                    break
            if picture_h * min(aspects[one] for one in row) < least_px:
                # A row the floor refuses is not a row: its screens print in the band, where a small
                # picture is a small picture and not a wall's only idea of a screen.
                break
            whole_row = picture_h >= wanted
            taken = 0.0
            for index in row:
                left = (
                    round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
                )
                taken += aspects[index]
                right = (
                    round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
                )
                frames[index] = (left, top, max(1, right - left), picture_h)
                count += 1
            top += picture_h + caption_px
            if top - y >= height:
                break
        return frames, top - y, count

    if row_cap is not None:
        rows = rows[:row_cap]
    if not rows:
        return frames, 0, 0
    plans: list[_Plan] = []
    for row in rows:
        total = sum(aspects[one] for one in row)
        wanted = width / max(1e-6, total)
        cap = min(caps[one] for one in row)
        desired = max(1, round(min(wanted, cap)))
        taken = 0.0
        columns: dict[int, tuple[int, int]] = {}
        for index in row:
            left = round(x + desired * taken)
            taken += aspects[index]
            right = round(x + desired * taken)
            columns[index] = (left, max(1, right - left))
        caption = max(caption_for(index, columns[index][1]) for index in row)
        min_h = math.ceil(least_px / max(1e-6, min(aspects[one] for one in row)))
        min_h = max(min_h, math.ceil(wanted * row_floor_share))
        if portrait_floor_px > 0:
            for index in row:
                if aspects[index] < 1:
                    min_h = max(min_h, math.ceil(portrait_floor_px / max(1e-6, aspects[index])))
        min_h = min(min_h, max(1, round(cap)))
        plans.append(
            _Plan(
                row=row,
                desired=desired,
                min_h=max(1, min_h),
                caption=caption,
                columns=columns,
            )
        )
    for at, plan in enumerate(plans):
        if int(plan["desired"]) < int(plan["min_h"]):
            plans = plans[:at]
            break
    if not plans:
        return frames, 0, 0
    if scale_to_fit:
        k = 0
        for candidate in range(len(plans), 0, -1):
            needed = sum(int(p["min_h"]) + int(p["caption"]) for p in plans[:candidate])
            if needed <= height:
                k = candidate
                break
        if k == 0:
            return frames, 0, 0
    else:
        used_room = 0
        k = 0
        for at, plan in enumerate(plans):
            step = int(plan["desired"]) + int(plan["caption"])
            if used_room + step > height:
                room = height - used_room
                if room >= int(plan["caption"]) + 24:
                    shrink = min(
                        int(plan["desired"]),
                        round(room) - int(plan["caption"]),
                    )
                    if (
                        shrink >= int(plan["min_h"])
                        and shrink >= int(plan["desired"]) * row_floor_share
                    ):
                        plans[at] = _Plan(
                            row=plan["row"],
                            desired=shrink,
                            min_h=plan["min_h"],
                            caption=plan["caption"],
                            columns=plan["columns"],
                        )
                        used_room += shrink + int(plan["caption"])
                        k += 1
                break
            used_room += step
            k += 1
        if k == 0:
            return frames, 0, 0
    chosen = plans[:k]
    captions = [int(p["caption"]) for p in chosen]
    desired = [int(p["desired"]) for p in chosen]
    mins = [int(p["min_h"]) for p in chosen]
    if scale_to_fit and sum(desired) + sum(captions) > height:
        available = max(0, height - sum(captions))
        lo, hi = 0.0, 1.0
        for _step in range(32):
            mid = (lo + hi) / 2
            trial = [max(mins[at], int(desired[at] * mid)) for at in range(k)]
            if sum(trial) <= available:
                lo = mid
            else:
                hi = mid
        heights = [max(mins[at], int(desired[at] * lo)) for at in range(k)]
        while sum(heights) > available:
            for at in range(k):
                if heights[at] > mins[at] and sum(heights) > available:
                    heights[at] -= 1
    else:
        heights = list(desired)
    top = y
    count = 0
    for at, plan in enumerate(chosen):
        row = plan["row"]
        columns = plan["columns"]
        for index in row:
            left, column_w = columns[index]
            frames[index] = (left, top, column_w, heights[at])
            count += 1
        top += heights[at] + captions[at]
    return frames, top - y, count


def _band_px(
    aspects: Sequence[float], rest: Sequence[int], room: int, width: int, *, gap_px: int
) -> int:
    """The height of the band at the page's foot: one row of the frames the sheet could not seat.

    The band is a justified row like any other, so its height is the measure divided by the sum of
    its frames' aspects — and it may never be taller than the room the sheet left. A band with no
    room is no band.
    """
    if not rest or room <= gap_px:
        return 0
    justified = round(width / max(1e-6, sum(aspects[one] for one in rest)))
    return max(0, min(justified, room - gap_px))


def _board(
    aspects: Sequence[float],
    caps: Sequence[float],
    weights: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    least_px: int,
    caption_px: int,
    row_floor_share: float,
    size_floor: float = 0.0,
    gap_px: int = 0,
    band_floor_px: int = 1,
    portrait_floor_px: int = 0,
    caption_for: Callable[[int, int], int] | None = None,
    row_cap: int | None = None,
    scale_to_fit: bool = False,
) -> tuple[list[tuple[int, int, int, int] | None], int, int]:
    """The sheet: screens at their pictures' own shapes, filled to the page, one lead if it earns.

    **The objective, stated as the comparison the code makes.** Every candidate is a number of
    frames per row and a lead row. A candidate is ranked by, in order:

    1. `complete` — every screen either sits in a full row or in the band at the foot, and the
       band's frames print at least `band_floor_px` tall (a 1 px band is not a page);
    2. `keeps_floor` — the shortest *height* over the tallest *height* is at least the desk's
       `size_floor` (`WallSpec.size_floor`, a relative share of HEIGHT, never of area or width);
    3. `fill` — the height the sheet and its band together use of the box;
    4. `tallest` — the height of the biggest screen (dominance);
    5. `count` — how many screens the sheet itself seats;
    6. `shortest` — the height of the smallest screen (legibility).

    Fill before dominance, and the floor before both: the page fills first, then one screen may
    dominate as far as the row allows, and never at the cost of a screen the row refuses. The
    band's floor is absolute as well as relative: a frame in the band is at least `band_floor_px`
    tall, so a page never reports success with an invisible band.

    Returns one picture's box per id (None for a frame the sheet did not seat: it prints in the
    band), the height the sheet took, and the height the band at its foot may print at.
    """
    width, height = box[2], box[3]
    if not aspects or width <= 0 or height <= 0:
        return [None for _one in aspects], 0, 0
    order = sorted(range(len(aspects)), key=lambda index: (-weights[index], index))
    best: tuple[tuple[float, ...], list[tuple[int, int, int, int] | None], int, int] | None = None
    for hold in range(1, len(aspects) + 1):
        for lead in range(0, hold):
            frames, used, count = _sheet(
                order,
                aspects,
                caps,
                box,
                hold=hold,
                least_px=least_px,
                caption_px=caption_px,
                row_floor_share=row_floor_share,
                lead=lead,
                portrait_floor_px=portrait_floor_px,
                caption_for=caption_for,
                row_cap=row_cap,
                scale_to_fit=scale_to_fit,
            )
            seated = [one for one in frames if one is not None]
            if not seated:
                continue
            rest = [index for index, one in enumerate(frames) if one is None]
            band = _band_px(aspects, rest, height - used, width, gap_px=gap_px)
            # A screen with nowhere to print: the layout does not seat the desk's tape. The band at
            # the foot is the place for a screen no full row can hold — the small frames a wall's
            # band exists for — so a band with any room at all seats the rest.
            complete = 0 if rest and band < band_floor_px else 1
            fill = used + (gap_px + band if rest and band else 0)
            # The band's frames are screens too: a page whose band prints bigger than its sheet
            # breaks the same floor a small screen would, so both are measured.
            heights = [one[3] for one in seated] + ([band] if rest and band else [])
            tallest = max(heights)
            shortest = min(heights)
            keeps_floor = 1 if shortest >= size_floor * tallest else 0
            # A complete layout is judged by what it fills; a layout that cannot seat the tape is
            # judged by what it does seat, so a page never prefers three tall screens to eight.
            rank = (
                float(complete),
                float(keeps_floor),
                float(fill if complete else count),
                float(count if complete else fill),
                float(tallest),
                float(shortest),
            )
            if best is None or rank > best[0]:
                best = (rank, frames, used, band)
    if best is None:
        return [None for _one in aspects], 0, 0
    _rank, frames, used, band = best
    return frames, used, band
