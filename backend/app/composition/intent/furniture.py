"""A page's job, and what the job costs: the two role words, the schedule, and the reserve.

`docs/paper-pages.md` "The page archetypes", ADR-0071 §2-§3, `docs/paper-stance-build.md` §3. The
sequence pass (`pages.py`) chooses a role for each page; this module is how the paginator learns
which role a page has and how much a page of that role reserves before a single row is placed.

**Why the role and the reserve share a home.** The reserve is the only thing a role costs the
page, so a module that could name a role without charging for it, or charge for it without naming
it, is half a rule in each place. `capacity_for` is the charge and `role_for` is the name; both
are here, and `PageBox` (geometry) is what turns the reserve into a content height.

**Why not in `geometry` or `folding`.** `geometry` is the box's own numbers and imports nothing
from the paper; `folding` is below `pagination`, so a rule the paginator needs cannot live there
without a cycle. This module imports nothing from `app.composition.intent`, which is what lets
both of them use it.

**Two numbers are history, the rest are arithmetic.** `PageBox.furniture_front` and
`furniture_reading` are measured on a rendered page (see the comment on `A4`/`PHONE`). A role
that has never been drawn gets `ROLE_FURNITURE_LINES` lines of the box's own type on top of the
reading reserve — its head at its own step, its deck and its clearance — because a browser is not
available to the planner and a reserve that is too long only leaves the page rows it could have
used. A reserve that is too *short* prints the page taller than its box, so a new role rounds up,
and the first rendered page of each role is what corrects the number (M4).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from app.composition.stance.measure import CHARS_PER_EM, chars_in, derive_body_grid

if TYPE_CHECKING:  # the box is imported for its type only: this module imports nothing at runtime
    from app.composition.intent.geometry import PageBox

__all__ = [
    "HEAD_MEASURE_STEPS",
    "ROLE_FURNITURE_LINES",
    "HeadBlock",
    "capacity_for",
    "crown_px",
    "head_block",
    "head_step",
    "masthead_rows",
    "page_role",
    "page_unit",
    "page_unit_row",
    "reserve",
    "role_for",
    "table",
]

#: A page a paper prints when no sequence planned one: page one is the front, every page after it
#: reads. Both are archetypes (`archetypes.ROLE_ORDER`); they are spelled here because this module
#: is below `archetypes`, which imports the contract for the page floor.
FRONT: Final[str] = "front"
READING: Final[str] = "reading"

#: Lines of the box's own type that a role's furniture costs on top of the reading reserve:
#: the page's head at its own step, its deck and its clearance. `front` and `reading` are 0
#: because their reserves are measured on a rendered page; `catch-up` is 0 because it prints
#: continuations, whose chrome the reading page's number already covers. The other five are
#: estimates stated as arithmetic — a feature sets a 68px head (2.5 body lines) and a deck (1), a
#: turn a 112px head (4) and its deck — and the first rendered page of each role corrects them.
ROLE_FURNITURE_LINES: Final[dict[str, int]] = {
    FRONT: 0,
    READING: 0,
    "catch-up": 0,
    "index": 2,
    "close": 1,
    "briefs": 2,
    "department": 2,
    "photo_essay": 3,
    "feature": 4,
    "turn": 6,
}


def page_role(number: int) -> str:
    """A sheet's job when no sequence planned one: page one is the front, and every page after it
    reads.

    One home. `role_for` names a `Page` role with this fallback, the plan prints it, and a fold's
    identity binds it: a front page's furniture reserve and a reading page's differ by 226px, so
    the same blocks are not the same page on the two.
    """
    return FRONT if number == 1 else READING


def role_for(number: int, roles: Sequence[str] = ()) -> str:
    """The role the sequence chose for page `number`, or the front/reading rule when it chose none.

    A sequence is a schedule of pages in order; a page past its end is a continuation, which is
    what `page_role` says anyway. The paginator, the fold and the contract all ask this one
    function, so a plan cannot have two opinions about which page is number three.
    """
    if 1 <= number <= len(roles):
        return roles[number - 1]
    return page_role(number)


def crown_px(box: PageBox) -> float:
    """The crown a paper's first sheet draws: its nameplate **and** the dateline under it.

    The two reserves are a *difference*, and a difference is not a crown: the front's extra chrome
    over a reading page's is the nameplate, the dateline, the deck and the byline, while a reading
    page has no crown at all. Measured on `mixed-day` A4, the difference is **173.1px** and the
    drawn crown is **187.6px** — short by the dateline's own line (**15.0px** at `caption` 10.5 x
    1.43), which is why the dateline sat 7.6px into the body's first line (`TASK-DK0347`). So the
    crown is the difference **plus** that line, and the reserve charges both.
    """
    return (box.furniture_front - box.furniture_reading) + box.dateline_px


def page_unit(box: PageBox, role: str) -> tuple[float, float]:
    """The `(font_px, row_px)` a page of this role draws at: its size and its leading.

    **One author for the unit a page is measured and drawn in.** The page's own leading is the font
    its role draws at times the paper's leading factor — not a number taken from another page, and
    not a global the reader has to infer from the edition's type spec. Today every role of a paper
    draws its body at the stance's `body` step, so the pair is the same on every page; the point of
    stating it per page is that the *page* is the author, so a role that draws at another size
    states that size and nothing else changes (`TASK-DK0347`).
    """
    return box.font_px, box.line_px


def masthead_rows(box: PageBox, role: str) -> int:
    """The lines the crown **draws**, at the page's own leading, rounded **up**.

    The reader drew a page's top itself and guessed `mastheadRows: 0`, so the plan said nothing and
    the drawing invented it; then the plan stated a *difference of reserves* — `round(173.1 / 22.5)`
    = 8 — and a difference cannot be a crown. A reading page has no crown at all, so the front's
    extra chrome is the nameplate **and** the dateline, and the difference omits the second: the
    drawn crown is 187.6px against a 173.1px reserve, short by one caption line, and that line sat
    7.6px into the body's first line. The crown's own number is `crown_px`; this states it in rows,
    rounding **up** because a reserve that rounds down is a reserve that overlaps (`TASK-DK0347`).
    """
    if role != FRONT:
        return 0
    _font, row_px = page_unit(box, role)
    return max(1, math.ceil(crown_px(box) / row_px))


def page_unit_row(box: PageBox, role: str) -> dict[str, float | int]:
    """The page row's own unit and its crown, as the plan states them: four numbers, one author.

    `font_px`/`row_px` are the unit the page is measured and drawn in (`page_unit`); `masthead_rows`
    is the crown in those rows and `masthead_px` the same crown in px, so a drawing that keeps the
    rows can be checked against the reserve rather than against a count (`TASK-DK0347`).
    """
    font, row = page_unit(box, role)
    rows = masthead_rows(box, role)
    return {
        "font_px": font,
        "row_px": round(row, 2),
        "masthead_rows": rows,
        "masthead_px": round(rows * row, 1),
    }


def reserve(box: PageBox, role: str) -> float:
    """What a page of this role prints around its blocks, in this box's own points.
    The measured chrome reserves a head at the **bootstrap** size the old plan stated for every
    page (`box.line_px * 2`, the 45 that was drawn as a type size and charged as a height). A head
    is a box, so the role's own step replaces that bootstrap here, before a row is placed: a front
    whose 104px display title wraps to two lines is charged 180px, not 45.
    **What is deliberately not charged, with the number.** A `reading` page prints a head only when
    it *opens* a piece, and the paginator prices a page by its role, before it knows which page
    opens what. Charging every reading page the title step's two lines (+50px of capacity per
    column at A4) rebalances `long-read` enough that the page which used to end 437px short no
    longer can, and the opening that its air was for never prints. So a reading page keeps the
    bootstrap and the shortfall is stated rather than hidden: measured on `mixed-day` A4, a reading
    page draws a 46px title over 2 lines = 95px where 45 is reserved, 50px short (`Q7`, and the
    report of TASK-DK0352). The sequence is what can pay it: a page that opens a piece needs a role
    that names it as one.
    """
    base = box.furniture_front if role == FRONT else box.furniture_reading
    if role == FRONT:
        # The crown is the nameplate and the dateline (`crown_px`): the measured reserve holds the
        # nameplate, so the dateline's line is charged here rather than discovered by a drawing.
        base += box.dateline_px
    charged = ROLE_FURNITURE_LINES.get(role, 0) * box.line_px
    if role not in HEAD_ALWAYS:
        return base + charged
    return base + charged + head_block(box, role).h_px - head_bootstrap(box)


#: The roles whose head prints on every page of that role, so the reserve can charge it before its
#: words exist. `reading` and `catch-up` print one only on the page that opens a piece — a fact the
#: paginator does not have when it prices a page (`reserve` says what that costs and why).
HEAD_ALWAYS: Final[frozenset[str]] = frozenset(
    {"front", "feature", "department", "briefs", "index", "turn", "photo_essay", "close"}
)


#: The display steps a page's head may print at, in the order the plan reports them. One list, so
#: the box carries exactly the steps a head can use and `grid_of` records no others.
HEAD_MEASURE_STEPS: Final[tuple[str, ...]] = ("display", "feature", "title", "section", "deck")

#: The step each role's head prints at. A head is **one** piece of furniture at one size, and the
#: page's job decides which: a front leads with the paper's display step, a feature opener with its
#: feature step, and everything that is not a front is an inside page whose head is the title step
#: (`docs/paper-stance-build.md` §"The stance file"; the target's front is `700 104px/.86` and its
#: shared page `700 52px/.95`, two roles, two steps).
HEAD_STEP: Final[dict[str, str]] = {
    FRONT: "display",
    "feature": "feature",
    "department": "feature",
    "turn": "feature",
    "briefs": "title",
    "index": "title",
    "reading": "title",
    "catch-up": "title",
    "photo_essay": "title",
    "close": "section",
}

#: The lines a page of this role's head wraps to, when the words are not yet chosen. The paginator
#: prices a head before it knows what prints in it, so the count is stated and rounded **up**: a
#: reserve that is too long only leaves the page rows it could have used, and a reserve that is too
#: short prints the page taller than its box.
ROLE_HEAD_LINES: Final[dict[str, int]] = {
    FRONT: 2,
    "feature": 2,
    "department": 2,
    "turn": 2,
    "briefs": 2,
    "index": 2,
    "reading": 2,
    "catch-up": 1,
    "photo_essay": 1,
    "close": 1,
}


def page_head(box: PageBox, role: str, title: str = "") -> dict[str, object]:
    """The one field a plan page states about its head: the size of the step it prints at.
    `head_px` used to be 45 on every page — a font size charged as a height, and one size for a
    front, a second lead and a brief (`arch-bench/target/gaps.md` row 1). It is now the
    stance's step for the page's role, and the reader prints titles at it.
    **The box is the region's, and only the region's.** A page row already states `head` as the
    **words** a sheet prints (`printed_head`, on a page that carries two pieces). Stating the box
    under the same key overwrote them, so a mixed page declared a size where the measured round
    reads a title. `region_head` below is the box; this is the page's summary of its size.
    """
    # `pages[].head` stays the three **words** a sheet prints; the box belongs to `regions[].head`
    # alone. A field name that reuses an existing meaning is a silent second author.
    return {"head_px": round(head_block(box, role, title=title or None).px, 1)}


def region_head(box: PageBox, role: str, title: str = "", deck: str = "") -> dict[str, object]:
    """The head a reader draws above one region: a box, from its own words and this page's role.
    `reserve` charged the page's head by role before pagination, so a page cannot be over its box by
    its own head; this states the height those words really cost, and the region's own is
    authoritative over the page's summary (`page_head`).
    """
    return {"head": head_block(box, role, title=title or None, deck=deck).as_dict()}


#: The leading each head step **draws at** on the sheet, and the advance one character of it takes,
#: in em: `(leading, em)`. **Measured**, not derived from the stance's target leading, because the
#: sheet does not follow it for a head: `display` asks 0.86 and the browser drew a 108.17px line box
#: on 104px of type, which is a **1.04** leading. The advance was fitted on the same sheet — a
#: 21-character title ("The gauge and the wall") at 439.89px and 104px drew **4** lines, which puts
#: the advance at or below `439.89 / (104 x 5.25) = 0.806 em`; 0.80 is a point inside that bound.
#:
#: **One sample, and it is stated as one.** `CHARS_PER_EM = 0.473` was fitted on a 15px body and a
#: display face advances far wider — 0.80 against 0.473 is 1.7x — so the body factor cannot wrap a
#: head. A factor fitted to a single headline is a bound with an opinion, not a measurement: the
#: falsifier is the five A4 fronts in `harness-local/slice/out`, each checked for `lines` against
#: the lines the browser draws. Until that runs, this is the best statement available and it is
#: labelled as such.
DRAWN_HEAD: Final[dict[str, tuple[float, float]]] = {
    "display": (1.04, 0.80),
}


@dataclass(frozen=True)
class HeadBlock:
    """A page's head as a box with its **terms** stated, so `h_px` is checkable by arithmetic.

    `h_px = lines x line_px + deck_h_px + attribution_px`, and every term is on the record. A block
    that stated only `lines` and `h_px` left a reader unable to tell whether 338px was three lines
    of type, or two lines and a deck and an attribution: a sheet cannot obey an implication.
    `line_px` is `px x leading` at the leading the sheet **draws** (`DRAWN_HEAD`), `deck_h_px` is
    the deck's own lines at its own step, and `attribution_px` is the micro line under the title.
    """

    step: str
    px: float
    lines: int
    line_px: float
    deck_h_px: float
    attribution_px: float
    h_px: float
    measure_px: float

    def as_dict(self) -> dict[str, object]:
        return {
            "step": self.step,
            "px": round(self.px, 1),
            "lines": self.lines,
            "line_px": round(self.line_px, 2),
            "deck_h_px": round(self.deck_h_px, 2),
            "attribution_px": round(self.attribution_px, 2),
            "h_px": round(self.h_px, 1),
            "measure_px": round(self.measure_px, 1),
        }


def head_bootstrap(box: PageBox) -> float:
    """What the measured chrome already reserves for the head: the step the old plan stated.
    Two body lines (`box.line_px * 2` = 45 at A4) is the number every page used to print as
    `head_px`, and the reader drew it as a **type size** over one line. The chrome in
    `PageBox.furniture_front`/`furniture_reading` was measured on a page that drew that head, so
    the real block replaces it rather than being added to it.
    """
    return box.line_px * 2


def head_step(box: PageBox, role: str) -> tuple[str, float, float]:
    """The `(step, px, leading)` the head of a page of this role prints at.
    From the stance the box was set in, so no reader states a head size of its own. A box with no
    stance falls back to the bootstrap: two body lines is the only head a paper with no scale can
    price, and it is what the chrome was measured with.
    """
    name = HEAD_STEP.get(role, "title")
    for step, px, leading in box.head_steps:
        if step == name:
            return name, px, leading
    return "", head_bootstrap(box), 1.0


#: The line an attribution prints on, in px: the reader's own `ATTRIBUTION_PX`
#: (`frontend/src/lib/layout/fromPlan.ts`). It is furniture the head owns and nothing else charges,
#: so the plan states it rather than leaving the sheet to invent it.
ATTRIBUTION_PX: Final[float] = 18.0


def head_measure(box: PageBox, role: str) -> float:
    """The width the head actually prints at: the body's own measure, from `page_grid`.

    A two-column page's head spans both columns, and `page_grid` already answers that (`measure_w`
    of a 2-column body is the content box). A one-column page's head is that column, and measuring
    it at the box is the scope bug this docstring used to argue **for**: a box measured at a width
    nothing draws at.

    **The front's head is the sheet.** Its body now reads in the stance's columns (A4: 2 x 316.82
    + 24 = 657.64), so its display head spans them, which is the content box. This was the other
    half of the narrow front: at 439.89 the 104px head wrapped to **5** lines and 608.8px of an
    881px box, leaving 157px of body, so the front could not hold the story it opened.
    """
    if role == FRONT:
        return box.content_w
    grid = page_grid(box, role or READING)
    return grid.measure_w or box.content_w


def head_block(
    box: PageBox,
    role: str,
    title: str | None = None,
    *,
    deck: str = "",
    measure_px: float | None = None,
) -> HeadBlock:
    """The box a page's head charges, from the stance's step for its role and the page's measure.
    `title=None` asks what the paginator must reserve before the words are chosen: the role's
    stated line count. A real title is measured instead — its own characters against the head's
    own measure — because a display head is not a font size and its height is not one line.
    The head sets across **the region the placement draws in** (`head_measure`): a column on a
    one-column page, the content box on a two-column one. A front now draws in two, so its display
    head spans the sheet; when a front drew in one 439.89px column the plan said two lines and the
    browser drew five.
    """
    step, px, leading = head_step(box, role)
    measure = float(measure_px if measure_px is not None else head_measure(box, role))
    if not step:
        # No stance: the paper has no scale, so the chrome's own bootstrap head is the only one it
        # can price. One line of it is exactly what the measured chrome already reserves, and
        # charging more would shrink every page of a plan that states no type.
        return HeadBlock(
            step="",
            px=px,
            lines=1,
            line_px=head_bootstrap(box),
            deck_h_px=0.0,
            attribution_px=0.0,
            h_px=head_bootstrap(box),
            measure_px=measure,
        )
    drawn_leading, em = DRAWN_HEAD.get(step, (leading, CHARS_PER_EM))
    line_px = px * drawn_leading
    if title is None or px <= 0 or measure <= 0:
        lines = ROLE_HEAD_LINES.get(role, 1)
    else:
        per_line = max(1.0, measure / (px * em))
        lines = max(1, math.ceil(len(" ".join(title.split())) / per_line))
    # **The whole head, not the title alone.** A reader draws three things above the body: the
    # title at its step, the deck at *its* step, and the attribution line in micro type. Charging it
    # and leaving the other two to the sheet is how a page the plan called full drew past its
    # region on six of `long-read` A4's pages. The attribution is a line, not a step: it has no size
    # of its own in the scale, and `ATTRIBUTION_PX` is the reader's own number for it.
    deck_px, deck_leading = deck_step(box)
    deck_h_px = 0.0
    if deck.strip():
        per_deck = max(1.0, measure / (deck_px * CHARS_PER_EM))
        deck_lines = max(1, math.ceil(len(" ".join(deck.split())) / per_deck))
        deck_h_px = deck_lines * deck_px * deck_leading
    # A role whose head prints on every page of its role always pays the attribution line, even when
    # the paginator is pricing it before the words exist: it is the line under the title, not a
    # property of the words.
    attribution_px = ATTRIBUTION_PX if (title is not None or role in HEAD_ALWAYS) else 0.0
    # The sum, not a second formula: a sheet that sets this box cannot disagree with it.
    return HeadBlock(
        step=step,
        px=px,
        lines=lines,
        line_px=line_px,
        deck_h_px=deck_h_px,
        attribution_px=attribution_px,
        h_px=lines * line_px + deck_h_px + attribution_px,
        measure_px=measure,
    )


def deck_step(box: PageBox) -> tuple[float, float]:
    """The `(px, leading)` the deck prints at, or the title step when the stance states no deck."""
    for step, px, leading in box.head_steps:
        if step == "deck":
            return px, leading
    _name, px, leading = head_step(box, "reading")
    return (px, leading) if px > 0 else (box.font_px, box.line_h)



#: The sheet's grid: twelve units, which every region of a page spans (DK0298).
GRID_SPAN: Final[int] = 12

#: The roles that read as **one region** whatever the stance sets: a close is a note, a `turn`
#: changes gear by definition, and a photo essay is the picture (DK0298-B).
#:
#: **The front was in this set, and it was the narrow column.** "The front is an invitation" says
#: the front is one *region* of the sheet, not one *column* of it: listing it here gave a front the
#: stance's single-column cap (439.89px on A4, 217.7px of the sheet unused, 108.87 each side) and
#: made it the only page in the edition that disagreed with the grid `geometry.columns` states.
#: The owner's ruling: *the front fills the sheet* — the same grid as a reading page, with its
#: display head over both columns (`docs/paper-stance-build.md` §"The stance file"; TASK-DK0355).
ONE_COLUMN_ROLES: Final[frozenset[str]] = frozenset({"close", "turn", "photo_essay"})


@dataclass(frozen=True)
class PageGrid:
    """How one page's body is set: the region's span, the columns inside it, and the measure.

    `column_w` is a drawn column's width and `characters` what it holds at the body type step —
    the two numbers the surface and the measure rule agree on, from the one count
    (`stance.measure.chars_in`). `measure_w` is what the body draws
    at: the stance's single-column measure for one column, the whole content box for two.
    """

    columns: int
    span: int
    column_w: float
    gutter: float
    measure_w: float
    characters: float
    rule: tuple[int, int]
    why: str

    def as_dict(self) -> dict[str, object]:
        return {
            "span": self.span,
            "columns": self.columns,
            "column_w": round(self.column_w, 2),
            "gutter": round(self.gutter, 2),
            "measure_w": round(self.measure_w, 2),
            "characters": round(self.characters, 1),
            "rule": list(self.rule),
            "why": self.why,
        }


#: The roles whose body is set at the stance's **display** measure: the pages that open a piece's
#: breadth rather than carry the paper reading. The measure is a per-role number, not a universal
#: band (`docs/paper-north-star.md` demotes 52-62 characters to one study's measurement): a
#: newspaper column runs narrow, three of them at the display measure, two at the reading one.
#: The three-column measure cannot be read off a page's `movement` (showcase / deeper), because a
#: movement is decided after the pages exist and this count decides how full a page is before it is
#: placed (`harness-local/questions.md` Q7).
DISPLAY_MEASURE_ROLES: Final[frozenset[str]] = frozenset(
    {"feature", "department", "briefs", "index"}
)


def _band(box: PageBox, count: int) -> tuple[int, int]:
    """The stance's band for a body of `count` columns, or `(0, 0)` when it states none."""
    return box.rule_single if count < 2 else box.rule_multi


def _clears(box: PageBox, count: int) -> bool:
    """Would `count` columns hold what the stance's band asks for in one line?"""
    low, high = _band(box, count)
    if count < 2 or high <= 0:
        return True
    width = (box.content_w - (count - 1) * box.gutter) / count
    return low <= chars_in(width, box.font_px) <= high


def grid_columns(box: PageBox, role: str) -> int:
    """How many columns this page's body takes, from its role and the stance's own candidates.
    A page that opens a piece's breadth takes the **widest** count the stance offers that clears
    its band; a page that carries the paper reading takes the **narrowest** count of two or more
    that does. The band is the stance's, so this function states no measure number of its own.

    **The role is the only author of the grid.** There is no page number in this signature: a
    number that could contradict the role is how a front at page two was charged a reading page's
    room while the plan named it a front (TASK-DK0347). A caller that has only a position asks
    `room`, which resolves the position to a role first.
    """
    if box.columns < 2 or role in ONE_COLUMN_ROLES:
        return 1
    candidates = sorted(
        (count for count in box.counts_multi if count >= 2),
        reverse=role in DISPLAY_MEASURE_ROLES,
    )
    for count in candidates:
        if _clears(box, count):
            return count
    # Nothing the stance offers clears its band in this box: the count `grid_of` resolved is the
    # page this paper can draw, and a cell that invented another count would be a paper nobody
    # asked for.
    return box.columns


def page_grid(box: PageBox, role: str) -> PageGrid:
    """One page's body grid, from the box the stance set and the role the page carries."""
    columns = grid_columns(box, role)
    if columns < 2:
        width = box.measure_w or box.text_w
        why = "one column: a turn, a close and a picture page read wide"
    else:
        width = (box.content_w - (columns - 1) * box.gutter) / columns
        if columns == box.columns:
            why = f"{columns} columns: the stance's count, each a newspaper measure"
        elif role in DISPLAY_MEASURE_ROLES:
            why = (
                f"{columns} columns: the role opens a piece's breadth, so it takes the stance's "
                "display measure - a newspaper column, narrower than the reading one"
            )
        else:
            why = f"{columns} columns: the role carries the paper reading, so it takes the wider"
    return PageGrid(
        columns=columns,
        span=GRID_SPAN,
        column_w=width,
        gutter=box.gutter if columns > 1 else 0.0,
        measure_w=width * columns + (columns - 1) * box.gutter,
        # The band is the stance's own, carried on the box: a page that stated one of its own would
        # be the second author of the measure rule, and it was (30-45 here, 26-45 in `signal`).
        rule=_band(box, columns),
        # The body's drawn size, through `stance.measure.chars_in`: a column's characters and a
        # block's lines are then the same arithmetic (TASK-DK0326).
        characters=chars_in(width, box.font_px),
        why=why,
    )


def capacity_for(box: PageBox, role: str) -> float:
    """What a page of this role can hold after its own furniture, in the measure's heights.

    A feature reserves four lines more than a reading page, so it holds four rows fewer before
    anything is placed: the page is composed *for* its job rather than filled and then named.

    The columns come in here, and only here (TASK-DK0298 Phase B): a page of N columns holds N
    columns of `column_w`, which in the heights the estimator works in is `column_w / text_w` of
    a full-width unit each. A one-column page holds the stance's measure, not the box, so the
    paper plans the column it draws.
    """
    height = max(1.0, box.content_h - reserve(box, role))
    grid = page_grid(box, role)
    # N columns of the height the estimate states (a drawn column's height), which is why there is
    # no `column_w / text_w` share here any more: that share was the *second* correction for an
    # estimate counted at the box instead of the column (TASK-DK0321 review).
    return height * grid.columns


def room(box: PageBox, number: int, roles: Sequence[str] = ()) -> float:
    """The room page `number` has, after its role's furniture and its own columns.

    One home for the question every caller asks with the same two facts in hand: the number
    decides the role (`role_for`) and the grid (`page_grid`), and a caller that resolved either
    itself could disagree with the page the reader gets.

    **Use this only when the page's role is not yet decided** — a position the paginator is about
    to fill. A page that already carries a role asks `capacity_for`, so its charge cannot come
    from a number that says something else.
    """
    return capacity_for(box, role_for(number, roles))


def table(box: PageBox) -> dict[str, float]:
    """Every role's reserve in this box, for the plan: an authored number a reader can audit."""
    return {role: round(reserve(box, role), 1) for role in ROLE_FURNITURE_LINES}


def body_grid_dict(box: PageBox, voice: Any) -> dict[str, object]:
    """The edition's body grid as the plan states it (TASK-DK0298): the stance's count, tried.

    A phone is one column by definition, because the stance's list is about paper. The trial
    table comes with it: a count the box refused is evidence a reader can re-argue.
    """
    measure = voice.measure
    counts = (1,) if box.format == "phone" else measure.columns
    return derive_body_grid(
        measure, content_w=box.content_w, body_px=voice.scale.size("body"), counts=counts
    ).as_dict()
