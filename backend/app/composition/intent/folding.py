"""Earning a sheet: which pages survive, and which of them are short.

`pagination.py` places blocks by capacity; this module decides what the paper does with what it
placed. It is the one home for the fold pass (`earn_pages`) and for the two words that describe a
short page, so a page that is short carries a reason and a page that could move is not stranded.

It is a module because `pagination.py` was two jobs — placing blocks, and deciding which sheets
earn their paper — at 1,100 lines against a 700-line ceiling. The tests are the oracle for the
move: not one of them changed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Final

from app.composition.intent.geometry import PageBox
from app.composition.intent.pagination import (
    PAGE_FIT_TOLERANCE_PX,
    Fitted,
    PageFit,
    renumbered,
)
from app.composition.intent.terms import Finding, Reason

#: A page must earn its sheet: a segment that cannot fill this share of the content box is
#: folded into the page before it, grouped with its kind, held, or omitted. A sheet that holds
#: one line is not a page, it is a gap in the paper.
MIN_PAGE_SHARE: Final[float] = 0.22

#: Not a story: closing matter and paid copy, so a thin page of it moves no break and may join any
#: page. `other` is a second item with a story of its own (Q44 #1, #5).
FURNITURE: Final[frozenset[str]] = frozenset({"closing", "sponsor"})


def _owner(owner: Mapping[int, tuple[str, str, str | None]], block: int) -> tuple[str, str]:
    """(story, kind) of the story a block belongs to. No row is not a story."""
    row = owner.get(block)
    return (str(row[0]), str(row[1] or "")) if row else ("", "")


def _prints(page: Fitted) -> bool:
    """Does this page put anything on paper? A folio with no row and no repeat is not paper."""
    return bool(page.blocks or page.repeats)


def _thin(
    page: Fitted, kinds: set[str], share: float, why: str, *, short: str, **numbers: Any
) -> Finding:
    """A short page keeps its sheet, and its record says which kind of short it is.

    `short` becomes the code: `page.thin.accidental` (a tail that could have fitted on the page
    before and did not) or `page.thin.by-design` (the composition put the shortness there, or the
    capacity did and nothing can move). The class is the code, so a reader of the register never has
    to open a param to know what it is looking at. `numbers` carries the measurement that decided.
    """
    counted = {"blocks": list(page.blocks), "kinds": sorted(kinds), "px": round(page.used_px, 1)}
    stated = {"page": page.number, "share": round(share, 3), "why": why}
    return Finding(f"page.thin.{short}", {**counted, **stated, **numbers})


def earn_pages(
    fit: PageFit,
    *,
    owner: Mapping[int, Any],
    box: PageBox,
    kinds_that_may_be_held: frozenset[str] = frozenset({"closing", "sponsor", "other"}),
    measured_page_px: Mapping[int, float] | None = None,
) -> PageFit:
    """A boundary does not automatically earn a sheet.

    `MIN_PAGE_SHARE` only **finds** candidates: it says which pages are worth asking about, never
    that a page is wrong (Q35). A candidate folds into the page before it when its material is the
    same piece and the merge fits (`page.folded`). Every other candidate keeps its sheet and records
    which kind of short it is: `page.thin.accidental` for a tail that could have fitted and was
    stranded, `page.thin.by-design` for a page the composition made short. Furniture
    with no page of its own kind to join is held (`segment.held`); a page that prints nothing is not
    a page (`page.empty`). Nothing is ever silently dropped.

    A fold moves a break a reader may be using, so it may not straddle two pieces of material: the
    thin page must be the tail of the piece the page before it carries, or it must be the edition's
    **last** content page and open a piece of its own — a boundary the paginator already cut, so the
    merged page prints that piece's opener (Q31 #3, Q30 rule 2).

    **Fit is measured, not added.** Two planned page heights are not a page: they leave out the
    page's furniture, the sheet's gap and the browser's line breaking. `measured_page_px` is what
    the last render drew, by page number, and it may only **refuse** a merge: the height drawn for a
    number can belong to a page that held less, so a height inside the box says only "that page did
    not overflow" and is no permit. A height over the box is a fact about the page the fold would
    make, and it vetoes. Whichever it is, the record carries `planned_px`, `measured_px`, `box_px`
    and `measured`, so an estimate is never reported as a fit somebody saw.
    """
    findings: list[Finding] = list(fit.findings)
    # A page that prints nothing is not a page: it goes, and it says so, because the folio counts
    # what printed.
    findings.extend(
        Finding("page.empty", {"page": page.number, "why": "no row and no repeat: nothing printed"})
        for page in fit.pages
        if not _prints(page)
    )
    pages: list[Fitted] = [page for page in fit.pages if _prints(page)]
    if not pages:
        return PageFit((), tuple(findings))
    rebuilt: list[Fitted] = [pages[0]]
    for index, page in enumerate(pages[1:], start=2):
        capacity = box.capacity(page.number)
        share = page.used_px / capacity if capacity else 1.0
        if share >= MIN_PAGE_SHARE:
            rebuilt.append(page)
            continue
        previous = rebuilt[-1]
        pieces = {_owner(owner, block) for block in page.blocks}
        kinds = {kind for _, kind in pieces}
        stories = {story for story, _ in pieces}
        previous_story, _ = _owner(owner, previous.blocks[0])
        # Three ways a merge is honest. The thin page is the tail of the piece the page above it
        # carries (the same story key: two items of one kind are still two stories). Or its
        # material is furniture, which moves no story break and may join any page. Or it is the
        # edition's **last** content page and opens a piece of its own: the paginator already cut
        # that boundary, so the merged page prints the new piece's opener (Q31 #3, Q30 rule 2).
        same_piece = bool(previous_story) and stories == {previous_story}
        furniture_only = bool(kinds) and kinds <= FURNITURE
        introduced = index == len(pages) and page.reason.code == "break.segment-start"
        if not (same_piece or furniture_only or introduced):
            findings.append(
                _thin(
                    page,
                    kinds,
                    share,
                    "its piece was opened on another page: a fold moves a break mid-story",
                    short="by-design",
                )
            )
            rebuilt.append(page)
            continue
        planned = previous.used_px + page.used_px
        rendered = None if measured_page_px is None else measured_page_px.get(previous.number)
        # The paper may only **refuse** a merge. A page number is not a page: the height drawn for
        # number N may belong to a page that held fewer blocks, so a height inside the box says
        # only "that page did not overflow" and is no permit for a taller merge. A height *over*
        # the box is a fact about the page the fold would make, and it vetoes (Q31 #2).
        if rendered is not None and rendered - box.page_h > PAGE_FIT_TOLERANCE_PX:
            findings.append(
                _thin(
                    page,
                    kinds,
                    share,
                    "the page that holds both printed taller than its box",
                    short="accidental",
                    planned_px=round(planned, 1),
                    measured_px=round(rendered, 1),
                    box_px=round(box.page_h, 1),
                )
            )
            rebuilt.append(page)
            continue
        if planned <= box.capacity(previous.number):
            # The page folds into the one before it: its number becomes that page's. What the plan
            # adds and what the paper drew both travel; `measured` says which of them decided.
            findings.append(
                Finding(
                    "page.folded",
                    {
                        "page": page.number,
                        "into": previous.number,
                        "blocks": list(page.blocks),
                        "kinds": sorted(kinds),
                        "px": round(page.used_px, 1),
                        "share": round(share, 3),
                        "planned_px": round(planned, 1),
                        "measured_px": None if rendered is None else round(rendered, 1),
                        "box_px": round(box.page_h, 1),
                        "measured": rendered is not None,
                    },
                )
            )
            rebuilt[-1] = replace(
                previous,
                blocks=previous.blocks + page.blocks,
                used_px=previous.used_px + page.used_px,
                overflow_px=0.0,
                reason=Reason(
                    "break",
                    "break.folded",
                    {
                        "folded_page": page.number,
                        "blocks": len(page.blocks),
                        "used_px": round(page.used_px, 1),
                    },
                ),
                shrunk=previous.shrunk + page.shrunk,
                pictures=previous.pictures + page.pictures,
                repeats=previous.repeats + page.repeats,
            )
            continue
        # It cannot fold: the page before it has no room for it.
        if (same_piece or furniture_only) and kinds <= kinds_that_may_be_held:
            findings.append(
                Finding(
                    "segment.held",
                    {
                        "page": page.number,
                        "blocks": list(page.blocks),
                        "kinds": sorted(kinds),
                        "px": round(page.used_px, 1),
                        "share": round(share, 3),
                        "why": "furniture thinner than a page, and it does not fit elsewhere",
                    },
                )
            )
            continue
        else:
            findings.append(
                _thin(
                    page,
                    kinds,
                    share,
                    "it does not fit into the page before it",
                    short="accidental",
                )
            )
        rebuilt.append(page)
    # A page's new number is its place in the rebuilt set; a removed page keeps the number its
    # record names. One map, applied to every finding that names a page, so a record and the
    # artifact speak the same numbers: `image-heavy` phone once recorded a continuation 16 -> 17
    # that printed on 18 -> 19, and the plan could not find the paragraph on either page.
    renumber: dict[int, int] = {page.number: index + 1 for index, page in enumerate(rebuilt)}
    # Renumber after folding or holding. `replace` reads the fields from the one definition of
    # the page, so a field added later cannot be dropped here by a hand-written constructor.
    numbered = [replace(page, number=index + 1) for index, page in enumerate(rebuilt)]
    return PageFit(tuple(numbered), renumbered(findings, renumber))
