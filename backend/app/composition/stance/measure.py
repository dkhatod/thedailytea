"""The measure rule: how wide a column may be, how many characters it holds, and how many columns.

`typography` owns the scale — ten sizes on a 2.5px grid. This module owns the other half of the
craft layer: the horizontal facts, which are the ones a *column count* is derived from (ADR-0071
§5, and see `docs/paper-stance-build.md`).

**Two character ranges, because a column is not a page.** `characters` (52-62) is the single-column
reading rule. A multi-column body obeys `characters_multi` (30-45), and the two are needed together:
52 characters in two A4 columns needs 804px of a 793.7px page, so one range would make multi-column
A4 geometrically impossible (TASK-DK0298). Real newspaper columns run 30-45 characters.

**`columns_body` is a preference list, not a promise.** The stance says which counts its voice would
use; this module tries them in the stance's own order and returns the first whose column clears the
multi-column floor. If none clears it, the refusal names the count and the number — a box that
quietly drew the widest legal count would be drawing a paper nobody asked for.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from app.composition.stance.typography import ScaleError

_TEXT_KINDS: Final = "type_scale"
_MEASURE_KINDS: Final = "measure"
_COLUMN_KINDS: Final = "columns"

#: The gap between two body columns, in px. The sheet's own 1.5rem gap, and a newspaper gutter at
#: A4's 15px body; the plan states it, so the surface never types it. Phase B may pass its own.
GUTTER_PX: Final = 24.0

#: Characters per em, as `intent/geometry.py` already estimates a column's line, and as the slice
#: surface's token reader does. One approximation, three readers, so they cannot disagree by 1ch.
#:
#: **0.473 is measured, not chosen.** The hand-composed target prints its three-column body at
#: 232.7px and 32.8 characters a line (`target/measured.json`, read from the rendered page by
#: `measure.mjs`), so one character advances `232.7 / 32.8 = 7.095px`, which at the drawn 15px body
#: is **0.473 em**. The 0.5 it used to hold was a guess, and it made every character count
#: 5.4% low (31.0 where the page draws 32.8), so every block estimate was 5.4% too tall and the
#: composer broke pages a shade early everywhere.
#:
#: **The model's error band, stated rather than hidden.** The target's shared page prints two
#: 353px columns at 47.9 characters, which implies 0.491 em, not 0.473. The two cannot both be
#: right inside half a character with one constant, because `measure.mjs` counts a column's
#: characters per line as *total characters over the lines the browser broke* — a density that
#: moves with the words, the hyphenation dictionary and the last, short line of every paragraph. So
#: this is a fit to the opening page's own measurement and its residual on the shared page is
#: **1.9 characters (3.9%)**;
#: `tests/test_composition_measure_and_head.py` records both numbers and fails a change to either.
#:
#: **It is a fit, not a fact.** A measurement of different text will disagree by up to about 4%,
#: because the quantity being fitted is a line density and the words decide it. Nobody should
#: tighten a rule on this constant without measuring the block in question: the exact number exists
#: (`intent/measure.py` measures the drawn lines, and `pagination.drawn_chars` is the estimate this
#: replaces; `harness-local/arch-bench/target/measure.mjs` is how the target's were taken). This
#: constant is the *planning* estimate, and a page is checked against the drawing, never against it.
CHARS_PER_EM: Final = 0.473

#: The narrowest legal multi-column range. Below 20 the eye cannot be asked to read a column; the
#: upper bound is the same 100 as the single-column rule.
MULTI_BOUNDS: Final = (20, 100)


@dataclass(frozen=True, slots=True)
class Measure:
    """How wide a column may be, how many characters it must hold, and whether it justifies.

    `justify_floor_in` is the narrowest column that may be justified: below it
    the word spaces gape and the column is set ragged right instead.
    """

    justify_floor_in: float
    columns: tuple[int, ...]
    # Exactly two: the fewest and the most characters a column may hold.
    # `measure_errors` refuses any other length.
    characters: tuple[int, ...]
    # The same, for a body of two or more columns. A newspaper column is shorter than a page-wide
    # measure by design; the single-column range stays what it is.
    characters_multi: tuple[int, int] = (30, 45)


@dataclass(frozen=True, slots=True)
class BodyGrid:
    """The column geometry a plan draws with, and the arithmetic that earned it.

    `tried` is every count the stance offered, in its order, with the characters its column would
    hold. A reader can see why the count that won won, and why a count that lost lost.
    """

    columns: int
    column_w: float
    gutter: float
    characters: float
    rule: tuple[int, int]
    tried: tuple[dict[str, object], ...]

    def as_dict(self) -> dict[str, object]:
        """The plan's own shape: `{columns, column_w, gutter}` and the evidence beside them."""
        return {
            "columns": self.columns,
            "column_w": self.column_w,
            "gutter": self.gutter,
            "characters": self.characters,
            "rule": list(self.rule),
            "tried": [dict(row) for row in self.tried],
        }


def measure_errors(measure: Measure) -> tuple[ScaleError, ...]:
    """Every way this measure is wrong. Empty means it may be used."""
    errors: list[ScaleError] = []

    def bad(field: str, value: object) -> None:
        errors.append(
            ScaleError(
                code="bad_measure", params={"field": field, "value": value}, kind=_MEASURE_KINDS
            )
        )

    if not math.isfinite(measure.justify_floor_in) or measure.justify_floor_in < 0.5:
        # Under ~12mm no justification survives: the word spaces gape. A floor
        # that is not a number is not a floor either (nan passes `< 0.5`).
        bad("justify_floor_in", measure.justify_floor_in)
    if not measure.columns or (
        list(measure.columns) != sorted(set(measure.columns))
        or measure.columns[0] < 1
        or measure.columns[-1] > 6
    ):
        bad("columns_body", list(measure.columns))
    if len(measure.characters) != 2:
        bad("characters", list(measure.characters))
    elif not (40 <= measure.characters[0] < measure.characters[1] <= 100):
        # Below 40 the eye hunts for the next line; above 100 it loses the return.
        bad("characters", list(measure.characters))
    low, high = MULTI_BOUNDS
    if len(measure.characters_multi) != 2:
        bad("characters_multi", list(measure.characters_multi))
    elif not (low <= measure.characters_multi[0] < measure.characters_multi[1] <= high):
        # 30-45 is the proposed rule; the bounds here only refuse a range that cannot be a
        # newspaper column, because the honest floor for a voice is the stance's to choose.
        bad("characters_multi", list(measure.characters_multi))
    return tuple(errors)


def validate_measure(measure: Measure) -> Measure:
    """Refuse a measure that cannot be read, or return it for chaining."""
    errors = measure_errors(measure)
    if errors:
        raise errors[0]
    return measure


def chars_in(width_px: float, body_px: float) -> float:
    """The characters a column of `width_px` holds at `body_px`, to one decimal."""
    return round(width_px / (body_px * CHARS_PER_EM), 1)


def column_w(content_w: float, columns: int, gutter: float) -> float:
    """One column's width: the content box less its gutters, divided evenly."""
    return round((content_w - (columns - 1) * gutter) / columns, 2)


def derive_body_grid(
    measure: Measure,
    *,
    content_w: float,
    body_px: float,
    gutter: float = GUTTER_PX,
    counts: tuple[int, ...] | None = None,
) -> BodyGrid:
    """The first count the stance offers whose column clears its multi-column floor.

    A one-column body is the measure itself, not the box: the single-column rule caps the line at
    `characters[1]` characters, which is what the surface has always drawn (`min(text-w, 62ch)`).
    Two columns and up obey `characters_multi`; the count that keeps a newspaper column wins, and
    the first count offered that does not is refused with its own number.
    """
    tried: list[dict[str, object]] = []
    for columns in measure.columns if counts is None else counts:
        if columns == 1:
            # The page-wide measure: the stance's own cap, never the whole content box.
            width = round(min(content_w, measure.characters[1] * body_px * CHARS_PER_EM), 2)
            rule = (measure.characters[0], measure.characters[1])
        else:
            width = column_w(content_w, columns, gutter)
            rule = measure.characters_multi
        chars = chars_in(width, body_px)
        # A one-column body is the page-wide measure, capped: the format offers no choice to
        # check, and a phone's column is narrow because the device is, not because a stance
        # asked for a short line. Two columns and up must clear the multi-column floor.
        legal = True if columns == 1 else rule[0] <= chars <= rule[1]
        tried.append(
            {
                "columns": columns,
                "column_w": width,
                "characters": chars,
                "rule": list(rule),
                "legal": legal,
            }
        )
        if legal:
            return BodyGrid(
                columns=columns,
                column_w=width,
                gutter=gutter if columns > 1 else 0.0,
                characters=chars,
                rule=rule,
                tried=tuple(tried),
            )
    first = tried[0]
    raise ScaleError(
        code="below_floor",
        kind=_COLUMN_KINDS,
        params={
            "columns": first["columns"],
            "column_w": first["column_w"],
            "characters": first["characters"],
            "floor": measure.characters_multi[0],
            "content_w": content_w,
            "tried": tried,
        },
    )
