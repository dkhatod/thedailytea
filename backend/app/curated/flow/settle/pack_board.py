"""The board's filling: an exact search over the bands a page can be cut into.

A board is a run of pictures scaled so that each **band** — a contiguous run of pictures, their
frames and their gutters — exactly fills the measure. That is the whole reason a band has no
horizontal gap: a band is not a row that happens to look even, it is a row that *cannot* be uneven,
because its height is not chosen. Given the pictures in a band, the height is the one that makes
their boxes add up:

    H = (W - 2·border·k - gutter·(k-1)) / (a_1 + … + a_k)

So the only decision left is **where the bands end**, and that is a finite, exactly solvable
problem: cut an ordered list into contiguous runs, one run per band, minimizing what the style says
a bad cut costs. `_search` walks that space with memoization and prices one thing: the rhythm the
bands keep plus the air the page leaves. It is exact within `max_band_cells`, which the tests prove
by enumerating every partition of a small page.

Three things are hard constraints, never prices:

- **No picture is upscaled**: a band whose scale would print any picture wider than its own ceiling
  is not a band this board will print (ADR-0094).
- **No picture is printed unreadably narrow**: the same, at `min_cell_w`.
- **No picture is cropped**: a cell's image box is its own aspect at the height the band found.

And when the page is full the material continues in its own order: a board is a shelf, and a shelf
that ends is not a shelf that lies. A picture that could never print on any page is refused once,
with the rule that refused it, and the fill carries on past it.

Every number the algorithm uses is a style row (ADR-0134 §1.5): the rhythm, the four spacings, the
frame, the readable floor, the band's ceiling and the three weights. Nothing here is a constant a
designer would want to move.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from app.curated.contracts.board import (
    BoardBand,
    BoardBox,
    BoardCell,
    BoardEntry,
    BoardGap,
    BoardPlan,
    BoardRules,
)
from app.curated.contracts.common import Reason


@dataclass(frozen=True)
class _Run:
    """One band as the search sees it: the pictures it holds and the scale it is printed at."""

    start: int
    cells: int
    height: int
    target: int
    cost: float


def band_height(aspects: float, *, measure: int, gutter: int, cells: int, border: int = 0) -> int:
    """The one height at which `cells` pictures, their frames and their gutters fill `measure`."""
    if aspects <= 0:
        raise ValueError("a band states a picture's aspect")
    room = measure - border * 2 * cells - gutter * (cells - 1)
    return max(1, round(room / aspects))


def band_widths(
    aspects: tuple[float, ...],
    *,
    measure: int,
    gutter: int,
    height: int,
    border: int = 0,
) -> tuple[int, ...]:
    """Each picture's width at `height`; the leftover pixels are shared out fairly.

    Exactness is the invariant: `sum(widths) + 2·border·k + gutter·(k-1) == measure` for every band
    the board prints, which is what "no whitespace" means here. The leftover pixels go to the
    pictures with the largest fractional part, one each, so no single picture carries the rounding
    of its band-mates and every aspect stays inside a pixel.
    """
    room = measure - border * 2 * len(aspects) - gutter * (len(aspects) - 1)
    exact = [height * aspect for aspect in aspects]
    widths = [int(one) for one in exact]
    # A rounded-up height makes the sum overshoot as easily as undershoot, so the leftover is
    # settled both ways: the pixels go to the largest fractional parts, and any excess comes off
    # the smallest. Fair either way, exact always, and no aspect leaves its pixel.
    diff = room - sum(widths)
    by_fraction = sorted(
        range(len(aspects)), key=lambda one: exact[one] - widths[one], reverse=diff > 0
    )
    step = 0
    while diff != 0 and by_fraction:
        index = by_fraction[step % len(by_fraction)]
        if diff > 0:
            widths[index] += 1
            diff -= 1
        elif widths[index] > 1:
            widths[index] -= 1
            diff += 1
        else:
            by_fraction = [one for one in by_fraction if widths[one] > 1] or by_fraction
        step += 1
        if step > 10 * room:  # a measure cannot need more than a pixel per pixel
            break
    return tuple(widths)


def _band_cost(height: int, blocks: tuple[int, ...], *, target: int, rules: BoardRules) -> float:
    """What a band pays: how far it misses the rhythm, and how ragged its foot is.

    The deviation is *relative*, so a tall band and a short one are judged on the same scale, and it
    is priced once per picture because every picture in the band carries the miss. The foot term is
    the spread of the words under the pictures over the target: a band whose captions end at four
    different heights is the one a reader sees as untidy.
    """
    reference = max(1, target)
    miss = abs(height - reference) / reference
    spread = (max(blocks) - min(blocks)) / reference if blocks else 0.0
    return (miss**rules.deviation_power) * len(blocks) + rules.evenness_weight * spread


def _search(
    items: tuple[BoardEntry, ...], box: BoardBox, rules: BoardRules
) -> tuple[float, tuple[_Run, ...]]:
    """The page's bands, chosen by one cost: the rhythm it keeps and the air it leaves.

    The page's price is `Σ band costs + fill_weight · (the air beneath its last band / the page)`.
    One scalar and not a ranking of objectives, because "print the most pictures" is the wrong thing
    to want: the material that does not print continues on the next page, and a page crammed to its
    foot at a rhythm nobody asked for is the page this algorithm exists to refuse.
    """
    _x, _y, measure, page_h = rules.measure(box)
    targets = rules.band_targets
    border = rules.border_px
    n = len(items)

    @cache
    def fill(start: int, top: int, band_index: int) -> tuple[float, tuple[_Run, ...]]:
        """`(price, runs)` from `start`, with the next band's top `top` pixels down the page."""
        spent = max(0, top - rules.band_gap_px)
        air = max(0, page_h - spent) / page_h
        best: tuple[float, tuple[_Run, ...]] = (rules.fill_weight * air, ())
        target = targets[band_index % len(targets)]
        for cells in range(1, min(n - start, rules.max_band_cells) + 1):
            run = items[start : start + cells]
            aspects = tuple(one.aspect for one in run)
            if any(aspect is None for aspect in aspects):
                break
            total = sum(aspect for aspect in aspects if aspect is not None)
            height = band_height(
                total, measure=measure, gutter=rules.gutter_px, cells=cells, border=border
            )
            widths = band_widths(
                tuple(aspect for aspect in aspects if aspect is not None),
                measure=measure,
                gutter=rules.gutter_px,
                height=height,
                border=border,
            )
            printable = all(
                width >= rules.min_cell_w and (entry.ceiling_w is None or width <= entry.ceiling_w)
                for entry, width in zip(run, widths, strict=True)
            )
            if not printable:
                continue
            blocks = tuple(
                _block_at(entry, width) for entry, width in zip(run, widths, strict=True)
            )
            foot = height + rules.block_gap_px + max(blocks)
            if top + foot > page_h:
                continue
            price, rest = fill(start + cells, top + foot + rules.band_gap_px, band_index + 1)
            cost = _band_cost(height, blocks, target=target, rules=rules)
            total_price = cost + price
            if total_price < best[0] - 1e-9:
                best = (total_price, (_Run(start, cells, height, target, cost), *rest))
        return best

    price, runs = fill(0, 0, 0)
    return price, runs


def _block_at(entry: BoardEntry, width: int) -> int:
    """The words' height at `width`, from the measurements the caller took."""
    return entry.block_h(width)


def _never_printable(entry: BoardEntry, rules: BoardRules) -> bool:
    """A picture whose pixels can never hold a readable cell on any page."""
    if entry.aspect is None:
        return True
    if entry.ceiling_w is None:
        return False
    return entry.ceiling_w < rules.min_cell_w


def pack_page(
    entries: tuple[BoardEntry, ...],
    box: BoardBox,
    rules: BoardRules | None = None,
) -> BoardPlan:
    """Fill one page with as much of `entries` as fits, in the entries' own order."""
    rules = rules or BoardRules()
    x0, y0, measure, _page_h = rules.measure(box)
    gaps: list[BoardGap] = []
    reasons: list[Reason] = []

    printable: list[BoardEntry] = []
    for entry in entries:
        why = (
            "no_picture"
            if entry.aspect is None
            else "upscale"
            if _never_printable(entry, rules)
            else None
        )
        if why is not None:
            gaps.append(BoardGap(item_id=entry.item_id, why=why))
            reasons.append(
                Reason(
                    kind="layout", code="board.unplaced", params={"item": entry.item_id, "why": why}
                )
            )
            continue
        printable.append(entry)

    price, runs = _search(tuple(printable), box, rules)

    cells: list[BoardCell] = []
    bands: list[BoardBand] = []
    y = y0
    index = 0
    for band_index, run in enumerate(runs):
        frames = printable[run.start : run.start + run.cells]
        aspects = tuple(frame.aspect for frame in frames if frame.aspect is not None)
        widths = band_widths(
            aspects,
            measure=measure,
            gutter=rules.gutter_px,
            height=run.height,
            border=rules.border_px,
        )
        x = x0 + rules.border_px
        deepest = y
        for place, (frame, width) in enumerate(zip(frames, widths, strict=True)):
            block = _block_at(frame, width)
            cells.append(
                BoardCell(
                    item_id=frame.item_id,
                    x=x,
                    y=y,
                    w=width,
                    h_px=run.height,
                    block_h=block,
                    band=band_index,
                    index=place,
                    frame_px=rules.border_px,
                    tone=rules.border_tone,
                )
            )
            reasons.append(
                Reason(
                    kind="layout",
                    code="board.lead" if len(cells) == 1 else "board.cell",
                    params={
                        "item": frame.item_id,
                        "band": band_index,
                        "w_px": width,
                        "h_px": run.height,
                        "block_px": block,
                    },
                )
            )
            deepest = max(deepest, y + run.height + rules.block_gap_px + block)
            x += width + rules.border_px * 2 + rules.gutter_px
        bands.append(
            BoardBand(
                index=band_index,
                start=run.start,
                cells=run.cells,
                target_px=run.target,
                height_px=run.height,
                cost=run.cost,
                foot_px=deepest,
            )
        )
        reasons.append(
            Reason(
                kind="layout",
                code="board.band",
                params={
                    "band": band_index,
                    "cells": run.cells,
                    "target_px": run.target,
                    "h_px": run.height,
                    "cost": round(run.cost, 3),
                },
            )
        )
        y = deepest + rules.band_gap_px
        index = run.start + run.cells

    bottom = max((band.foot_px for band in bands), default=0)
    air = box.h - bottom
    if cells and air > rules.band_gap_px:
        # A board that ends on air says so, with the height it could not spend: no band of the
        # material that is left fills the measure at a width its pictures can print.
        reasons.append(
            Reason(
                kind="layout",
                code="board.air",
                params={"px": air, "share": round(air / box.h, 3), "bottom_px": bottom},
            )
        )

    rest = tuple(one.item_id for one in printable[index:])
    if rest:
        reasons.append(
            Reason(
                kind="layout",
                code="board.page_full",
                params={"item": rest[0], "bottom_px": bottom},
            )
        )

    return BoardPlan(
        cells=tuple(cells),
        bands=tuple(bands),
        gaps=tuple(gaps),
        rest=rest,
        reasons=tuple(reasons),
        bottom_px=bottom,
        cost=price,
    )


def pack(
    entries: tuple[BoardEntry, ...],
    box: BoardBox,
    rules: BoardRules | None = None,
    *,
    max_pages: int = 6,
) -> tuple[BoardPlan, ...]:
    """Fill as many pages as the material needs, up to `max_pages`.

    A page that prints nothing ends the run: it has already stated why, and a board can never loop
    on material that fits no page.
    """
    rules = rules or BoardRules()
    by_id = {one.item_id: one for one in entries}
    pages: list[BoardPlan] = []
    remaining = entries
    while remaining and len(pages) < max_pages:
        page = pack_page(remaining, box, rules)
        pages.append(page)
        if not page.rest:
            break
        remaining = tuple(by_id[item_id] for item_id in page.rest if item_id in by_id)
        if not page.cells:
            break
    return tuple(pages)
