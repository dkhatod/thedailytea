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
from typing import TYPE_CHECKING, Final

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


def capacity_for(box: PageBox, role: str) -> float:
    """What a page of this role can hold after its own furniture.

    A feature reserves four lines more than a reading page, so it holds four rows fewer before
    anything is placed: the page is composed *for* its job rather than filled and then named.
    """
    return max(1.0, box.content_h - reserve(box, role))


def table(box: PageBox) -> dict[str, float]:
    """Every role's reserve in this box, for the plan: an authored number a reader can audit."""
    return {role: round(reserve(box, role), 1) for role in ROLE_FURNITURE_LINES}
