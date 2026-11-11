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

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from app.composition.stance.measure import chars_in, derive_body_grid

if TYPE_CHECKING:  # the box is imported for its type only: this module imports nothing at runtime
    from app.composition.intent.geometry import PageBox

__all__ = [
    "ROLE_FURNITURE_LINES",
    "capacity_for",
    "page_role",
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


def reserve(box: PageBox, role: str) -> float:
    """What a page of this role prints around its blocks, in this box's own points."""
    base = box.furniture_front if role == FRONT else box.furniture_reading
    return base + ROLE_FURNITURE_LINES.get(role, 0) * box.line_px


#: The sheet's grid: twelve units, which every region of a page spans (DK0298).
GRID_SPAN: Final[int] = 12

#: The roles that read wide whatever the stance sets: the front is an invitation, a close is a
#: note, a `turn` changes gear by definition, and a photo essay is the picture (DK0298-B).
ONE_COLUMN_ROLES: Final[frozenset[str]] = frozenset({FRONT, "close", "turn", "photo_essay"})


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
    why: str

    def as_dict(self) -> dict[str, object]:
        rule = (30, 45) if self.columns > 1 else (52, 62)
        return {
            "span": self.span,
            "columns": self.columns,
            "column_w": round(self.column_w, 2),
            "gutter": round(self.gutter, 2),
            "measure_w": round(self.measure_w, 2),
            "characters": round(self.characters, 1),
            "rule": list(rule),
            "why": self.why,
        }


def grid_columns(box: PageBox, role: str, number: int | None = None) -> int:
    """How many columns this page's body takes. One author for a question two callers ask."""
    if box.columns < 2 or role in ONE_COLUMN_ROLES:
        return 1
    # A reading page is the stance's columns. The wide single-column body belongs to a `turn`, and
    # a turn earns its change (`archetypes.revalidate` refuses one whose page carries no device
    # spanning both columns, TASK-DK0320): a page that narrowed its body with nothing to justify it
    # was the reviewer's "the role styles vary but the track template does not".
    return box.columns


def page_grid(box: PageBox, role: str, number: int | None = None) -> PageGrid:
    """One page's body grid, from the box the stance set and the role the page carries."""
    columns = grid_columns(box, role, number)
    if columns < 2:
        width = box.measure_w or box.text_w
        why = "one column: a front, a turn, a close and a picture page read wide"
    else:
        width = (box.content_w - (columns - 1) * box.gutter) / columns
        why = f"{columns} columns: the stance's count, each a newspaper measure"
    return PageGrid(
        columns=columns,
        span=GRID_SPAN,
        column_w=width,
        gutter=box.gutter if columns > 1 else 0.0,
        measure_w=width * columns + (columns - 1) * box.gutter,
        # The body's drawn size, through `stance.measure.chars_in`: a column's characters and a
        # block's lines are then the same arithmetic (TASK-DK0326).
        characters=chars_in(width, box.font_px),
        why=why,
    )


def capacity_for(box: PageBox, role: str, number: int | None = None) -> float:
    """What a page of this role can hold after its own furniture, in the measure's heights.

    A feature reserves four lines more than a reading page, so it holds four rows fewer before
    anything is placed: the page is composed *for* its job rather than filled and then named.

    The columns come in here, and only here (TASK-DK0298 Phase B): a page of N columns holds N
    columns of `column_w`, which in the heights the estimator works in is `column_w / text_w` of
    a full-width unit each. A one-column page holds the stance's measure, not the box, so the
    paper plans the column it draws.
    """
    height = max(1.0, box.content_h - reserve(box, role))
    grid = page_grid(box, role, number)
    # N columns of the height the estimate states (a drawn column's height), which is why there is
    # no `column_w / text_w` share here any more: that share was the *second* correction for an
    # estimate counted at the box instead of the column (TASK-DK0321 review).
    return height * grid.columns


def room(box: PageBox, number: int, roles: Sequence[str] = ()) -> float:
    """The room page `number` has, after its role's furniture and its own columns.

    One home for the question every caller asks with the same two facts in hand: the number
    decides the role (`role_for`) and the grid (`page_grid`), and a caller that resolved either
    itself could disagree with the page the reader gets.
    """
    return capacity_for(box, role_for(number, roles), number)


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
