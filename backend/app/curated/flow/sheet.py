"""A contact sheet: a wall's frames, laid in justified rows that fill the page.

One procedure, and no shape in code: the frames arrive as shapes (each picture's envelope
aspect) and the weights decide the order and how many frames a row asks for. Every candidate
number-per-row is laid out and the one that fills the page with the most screens wins, so the
same material always gives the same sheet on both frames of a night.

**The first row may hold fewer frames than the rest** (`lead`). A contact sheet whose lead frame
runs the full measure and whose other frames stand three to a row is how a wall earns one dominant
screen without a second geometry: the sheet tries every lead from one frame to all of them and
keeps the layout that fills its box with the most screens, so the dominance follows the material's
own pixels rather than a number a designer pinned.

A screen is a picture with its words **under** it, never over it: the caption takes the foot of
the cell on the page's own ground, and the still's own burned-in lettering is never covered.
"""

from __future__ import annotations

from collections.abc import Sequence

#: The share of a row's own height below which the page does not squeeze a row: its frames go to
#: the strip under the sheet instead of printing as postage stamps.
ROW_FLOOR_SHARE = 0.62


def _sheet(
    order: Sequence[int],
    aspects: Sequence[float],
    caps: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    hold: int,
    least_px: int,
    caption_px: int,
    lead: int = 0,
) -> tuple[list[tuple[int, int, int, int] | None], int, int]:
    """One candidate contact sheet: `lead` frames in its first row, then `hold` a row.

    A screen is a picture with its words under it, never over it: the caption takes the foot of
    the cell on the page's own ground, so the still's own lettering is never covered (art-
    direction §5: a title card prints as an object, and a crop keeps clear of a word). The
    picture's height is what justifies the row, and never more than the file can fill.
    """
    x, y, width, height = box
    frames: list[tuple[int, int, int, int] | None] = [None for _one in aspects]
    rows: list[tuple[list[int], int]] = []
    if lead:
        rows.append((list(order[:lead]), lead))
    rest = order[lead:] if lead else list(order)
    rows.extend((list(rest[at : at + hold]), hold) for at in range(0, len(rest), hold))
    # Only a full row is laid as a row. The frames a full row cannot hold print in the band at the
    # page's foot, at the height the sheet left — never two frames stretched across the measure to
    # make a last row meet the margin, which reads as a pair the page did not mean.
    rows = [(row, wanted) for row, wanted in rows if len(row) == wanted]
    justified = [width / max(1e-6, sum(aspects[one] for one in row)) for row, _wanted in rows]
    top = y
    filled = 0
    count = 0
    for (row, _wanted), wanted in zip(rows, justified, strict=True):
        room = height - (top - y)
        cap = min(caps[one] for one in row)
        picture_h = max(1, round(min(wanted, cap)))
        row_h = picture_h + caption_px
        if room < row_h:
            picture_h = max(1, min(round(room) - caption_px, round(cap)))
            row_h = picture_h + caption_px
            if room < caption_px + 24 or picture_h * max(aspects[one] for one in row) < least_px:
                continue
            if picture_h < min(wanted, cap) * ROW_FLOOR_SHARE:
                # A row the page can only half fit is not a row: its screens keep their size
                # and print in the strip under the sheet, where the reader still meets them.
                continue
        total = sum(aspects[one] for one in row)
        whole_row = picture_h >= wanted
        taken = 0.0
        for index in row:
            left = round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
            taken += aspects[index]
            right = round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
            frames[index] = (left, top, max(1, right - left), picture_h)
            count += 1
        top += row_h
        filled = top - y
        if top - y >= height:
            break
    return frames, filled, count


def _board(
    aspects: Sequence[float],
    caps: Sequence[float],
    weights: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    least_px: int,
    caption_px: int,
) -> tuple[list[tuple[int, int, int, int] | None], int]:
    """A contact sheet: screens at their pictures' own shapes, filled to the page.

    The heaviest screen leads (the desk's own rank, weighted by its fact) and every candidate
    number-per-row is laid out, the one that fills the page with the most screens winning
    (`filled`, then `count`). The first row is tried with one frame fewer than the rest, down to a
    single frame, so a screen the material can justify to the full measure becomes the dominant.
    Nothing here is random, so both frames of a night agree and the same material always gives the
    same wall.

    Returns one picture's box per id (None for a screen that prints in the strip) and the
    height the sheet took. A screen's caption box is that box's foot: `caption_px` under it.
    """
    width, height = box[2], box[3]
    if not aspects or width <= 0 or height <= 0:
        return [None for _one in aspects], 0
    order = sorted(range(len(aspects)), key=lambda index: (-weights[index], index))
    best: tuple[list[tuple[int, int, int, int] | None], int, int] = ([], 0, 0)
    for hold in range(1, len(aspects) + 1):
        # A lead of one is the most the page can do for dominance; a lead equal to `hold` is the
        # plain grid, so the search is the same sheet with one fewer frame in its first row.
        for lead in (0, *(range(1, hold) if hold > 1 else ())):
            frames, filled, count = _sheet(
                order,
                aspects,
                caps,
                box,
                hold=hold,
                least_px=least_px,
                caption_px=caption_px,
                lead=lead,
            )
            if (filled, count) > (best[1], best[2]):
                best = (frames, filled, count)
    frames, filled, _count = best
    return frames, filled
