"""Which pages the page end's ladder may serve: the hole, asked of the page rather than a story.

`fill_last_page` found a hole by looking for a story's end mark. Only a read the paper *cut*
carries one, so a page that closed with the rest of an uncut read, or with a briefing's last row
under a closing rule, was invisible to every offer in the ladder: no balance, no coda, no own
picture, no 'From More', no stated air. The owner's ruling is that **a hole is a page whose run
has ended, whether or not it printed an end mark** — the constraint is page-level, not
story-level. This module answers that one question, so the ladder itself is not written twice
(ADR-0121: the material offers, the layout asks, one negotiation chooses by measured fit).

**This module owns the ladder's half of "a page with room", never the law's.** `page_air`
judges every page by the share of the *sheet* that stands empty (`page.slack_max_share`); this
one asks the narrower question the page end needs, over the *working area*: may a band be
offered here? A page can be a hole by the law and no hole for the ladder, and the reverse. The
one direction that matters is named in `unserved` below.

A page is a hole when all of these hold:

- it prints at least one story's words, and it is one desk's page (`Page.desk`). The offers a
  band may spend must be that page's own material, and a page two departments share owns none
  (the page's `desk` is empty exactly when the page is not one desk's);
- it may not breathe: `Page.air` is the cover's and the lead opener's licence, not a hole;
- no end mark closed on it. That is `page_end`'s own path, and it also offers the coda and the
  article's own picture, which a page with no read does not have;
- no later page continues its run (see `run_ended`);
- the air it keeps is at least the shape's `band_min_share`. Under that number no band could
  bid, so the page stays exactly as silent as it was: this module never spends a reason on a
  page the ladder's own window would refuse.

A hole is measured to the page's deepest ink inside the working area, *including* the closing
rule a run leaves behind, so a band stands under what the page already prints and never across
it. This is the same depth `fill_last_page` takes of a read's close, so the share it hands the
ladder is the share the ladder's window reads.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypedDict

from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame

from ..band_rows import plan_more_rows, printed_elsewhere

#: The roles whose ink rides in the page's margin, never in its working area: a folio and the
#: running masthead print past the foot and say nothing about the room a band has.
MARGIN = ("folio", "masthead")


def _is_ground(one: Primitive) -> bool:
    group = one.group_id or ""
    return one.role == "ground" or group == "ground" or group.endswith(":ground")


#: The group families a run's words flow in. A later page printing one of this page's own items
#: in one of these families continues the run; every other family *re-uses* the item without
#: continuing it — a breather's quote (`air:`), a rundown row (`rundown:`), More's row
#: (`more:`), a preview cell, a plate's caption. 1 Dec a4 p28's story is quoted on p30's
#: breather page, and the briefing run still ended on p28.
FLOW = ("body", "tail")


def _family(group_id: str | None) -> str:
    """The group's family: its prefix. `body:24` and `body:3` flow in one family."""
    return (group_id or "").split(":")[0]


def continues(paper: PagePlan) -> dict[int, int]:
    """The pages whose run goes on, and the nearest later page that carries it.

    The pages are in reading order, so one backward pass answers it: a page's run goes on when a
    later page flows one of the (item, family) pairs it flows, and the page a reader turns to is
    the first of those in reading order. `run_ended` is this answer's complement, so the predicate
    and the number a reader is given can never come from two different walks of the paper.
    """
    nearest: dict[tuple[str, str], int] = {}
    found: dict[int, int] = {}
    for page in reversed(paper.pages):
        mine = _flowing(page)
        later = [nearest[key] for key in mine if key in nearest]
        if later:
            found[page.n] = min(later)
        for key in mine:
            nearest[key] = page.n
    return found


def _flowing(page: Page) -> set[tuple[str, str]]:
    """The (item, family) pairs this page's words flow in: the run as a reader meets it."""
    return {
        (one.item_id, _family(one.group_id))
        for one in page.primitives
        if one.item_id and _family(one.group_id) in FLOW
    }


def run_ended(paper: PagePlan) -> set[int]:
    """The pages no later page continues: a run ends where its own flow stops.

    The pages are in reading order, so one backward pass answers it: a page's run has ended when
    none of the (item, family) pairs it flows has already printed on a later page.
    """
    carried = continues(paper)
    return {page.n for page in paper.pages if page.n not in carried}


def printed_items(paper: PagePlan) -> set[str]:
    """Every story the paper already prints somewhere: no page may print it a second time."""
    return {one.item_id for page in paper.pages for one in page.primitives if one.item_id}


def desk_items(desks: Sequence[DeskPlan], desk_id: str) -> set[str]:
    """The items one desk owns: the material its own pages are entitled to be offered."""
    return next((set(desk.item_ids) for desk in desks if desk.desk_id == desk_id), set())


class Hole(TypedDict):
    """One page's hole as the ladder reads it: whose page it is, its depth and its offers.

    `story` is the read that closed here, or empty on a page whose run ended with no mark.
    `owner` is the token every reason and every band names it by: the story id, or `desk:<id>`
    for a page no read closes on. `offers` is the material that page is entitled to be offered
    — one desk's, never the paper's — or None when no desk plan restricts it.
    """

    story: str
    owner: str
    offers: set[str] | None
    picture: bool
    top: int | float
    share: float
    coda: list[Primitive]
    own: list[Primitive]


def hole_depth(page: Page, frame: Frame, ended: set[int], min_share: float) -> int | None:
    """The depth this page's hole starts at, or None when the page is not a hole at all.

    The desk gate is deliberately *not* here: it decides who may be offered material, not
    whether the page is empty. `unserved` is that refusal named as data.
    """
    foot = frame.height_px - frame.margin_bottom_px
    if page.air or page.n not in ended:
        return None
    if any(one.end_mark is not None for one in page.primitives):
        return None
    if not any(one.item_id for one in page.primitives):
        return None
    top = max(
        (
            min(one.y_px + one.h_px, foot)
            for one in page.primitives
            if one.role not in MARGIN and not _is_ground(one)
        ),
        default=frame.margin_top_px,
    )
    if (foot - top) / max(1, foot) < min_share:
        return None
    return int(top)


def page_holes(paper: PagePlan, frame: Frame, min_share: float) -> dict[int, int]:
    """Every page the band ladder may be offered, with the depth its ink reaches.

    `min_share` is the shape's own `band_min_share`: the number the ladder's window reads, so a
    page too tight for any band is not even named, and the parameter moves both together.
    """
    ended = run_ended(paper)
    found: dict[int, int] = {}
    for page in paper.pages:
        depth = hole_depth(page, frame, ended, min_share)
        if depth is not None and page.desk:
            found[page.n] = depth
    return found


def unserved(paper: PagePlan, frame: Frame, min_share: float) -> dict[int, int]:
    """The holes the ladder may **not** serve, because no desk owns the page, with their depth.

    A page two departments share (the cross-desk briefing rundown) has an empty `Page.desk`,
    and a band spends *that page's own desk's* material: there is nothing it is entitled to be
    offered. So the ladder's refusal is a rule, not an oversight — which is exactly why the
    refusal has to be data. `day-2026-12-01-refetched` p29 is the measured case: a rundown page
    whose run has ended, 0.660 of the sheet standing empty under its last row and 637 px of
    slack the pour recorded and did not spend, and no ladder able to reach it. `page_air`'s law
    owns that page; this function is the other owner saying, in its own vocabulary, why it
    cannot.
    """
    ended = run_ended(paper)
    found: dict[int, int] = {}
    for page in paper.pages:
        depth = hole_depth(page, frame, ended, min_share)
        if depth is not None and not page.desk:
            found[page.n] = depth
    return found


def page_hole_entries(
    paper: PagePlan, plan: EditorialPlan, frame: Frame, min_share: float, foot: int
) -> dict[int, Hole]:
    """The page holes, as the ladder's own entries, keyed by page number.

    A page hole has no read of its own, so balance, the coda and the article's own picture have
    nothing to offer it: the band is asked, and the air the page keeps is stated like any other
    choice. What it may be offered is its own desk's unprinted material, and never a story the
    paper already prints.
    """
    already = set(printed_elsewhere(paper.pages))
    found: dict[int, Hole] = {}
    for number, top in page_holes(paper, frame, min_share).items():
        page = next(one for one in paper.pages if one.n == number)
        offers = desk_items(plan.desks, page.desk) | {
            item for desk, item in plan_more_rows(plan) if desk == page.desk
        }
        left = offers - already
        found[number] = {
            "story": "",
            "owner": f"desk:{page.desk}",
            "offers": left or None,
            "picture": any(one.type == "picture" for one in page.primitives),
            "top": top,
            "share": max(0, foot - top) / max(1, foot),
            "coda": [],
            "own": [],
        }
    return found
