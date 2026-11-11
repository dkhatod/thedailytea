"""Earning a sheet: which pages survive, and which of them are short.

`pagination.py` places blocks by capacity; this module decides what the paper does with what it
placed. It is the one home for the fold pass (`earn_pages`) and for the two words that describe a
short page, so a page that is short carries a reason and a page that could move is not stranded.
It is a module because `pagination.py` was two jobs — placing blocks, and deciding which sheets
earn their paper — at 1,100 lines against a 700-line ceiling. The tests were the oracle for the
move: not one of them changed.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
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


def candidate_key(blocks: Sequence[int], geometry: Mapping[str, Any]) -> str:
    """One identity for one fold candidate: the blocks the merged page would hold, in the box and
    geometry that decide what they cost.

    A folio is not an identity: that number may hold different blocks in the next plan. This module
    owns the key because it defines what a candidate is; `scripts/slice/build.py` imports it to key
    the pages the browser drew, rather than inventing a second notion.
    """
    body = {"blocks": sorted(blocks), "geometry": dict(geometry)}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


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

    `short` becomes the code: `page.thin.accidental` (a tail that could have fitted and did not) or
    `page.thin.by-design` (the composition made it short). The class is the code, so a reader never
    opens a param to know what it is looking at. `numbers` is the measurement that decided.
    """
    counted = {"blocks": list(page.blocks), "kinds": sorted(kinds), "px": round(page.used_px, 1)}
    stated = {"page": page.number, "share": round(share, 3), "why": why}
    return Finding(f"page.thin.{short}", {**counted, **stated, **numbers})


def earn_pages(
    fit: PageFit,
    *,
    owner: Mapping[int, tuple[str, str, str | None]],
    box: PageBox,
    kinds_that_may_be_held: frozenset[str] = frozenset({"closing", "sponsor", "other"}),
    rendered_pages: Mapping[str, float] | None = None,
) -> PageFit:
    """A boundary does not automatically earn a sheet.

    `MIN_PAGE_SHARE` only **finds** candidates: it says which pages are worth asking about, never
    that a page is wrong (Q35). A candidate folds into the page before it when the merge is honest
    and the plan fits (`page.folded`); every other candidate keeps its sheet with the kind of short
    it is. Furniture with no page of its own to join is held (`segment.held`); a page that prints
    nothing is not a page (`page.empty`). Nothing is ever silently dropped.

    **What may join what.** A merge moves a break a reader may be using, so story material joins
    only its own story: the thin page's blocks and the previous page's first block must carry the
    same story key, because two items of one kind are still two stories. A section transition
    inside one item keeps that key. Furniture may join any page. The edition's **last** content
    page may also join the page before it: the paginator cut that boundary, so the merge prints the
    new piece's opener (Q31 #3, Q30 rule 2).

    **A number is not a measurement.** Two planned heights are not a page, and a height looked up
    by folio is not this candidate: that number may have held different blocks. A rendered page is
    evidence only for the blocks it held in the box it was drawn in, so the channel is keyed by
    `candidate_key`. A match may only **refuse** a merge (Q42): a height over the box vetoes. No
    match records `verified: false`. Both records carry the key, so a refusal is recognisable.
    """
    findings: list[Finding] = list(fit.findings)
    # A page that prints nothing is not a page: it goes, and it says so (the folio counts prints).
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
        candidate = candidate_key(previous.blocks + page.blocks, box.as_dict())
        rendered = (rendered_pages or {}).get(candidate)
        planned = previous.used_px + page.used_px
        # The paper may only **refuse**: a height over this candidate's box vetoes it.
        if rendered is not None and rendered - box.page_h > PAGE_FIT_TOLERANCE_PX:
            findings.append(
                _thin(
                    page,
                    kinds,
                    share,
                    "the page that holds both printed taller than its box",
                    short="accidental",
                    candidate=candidate,
                    planned_px=round(planned, 1),
                    measured_px=round(rendered, 1),
                    box_px=round(box.page_h, 1),
                    verified=True,
                )
            )
            rebuilt.append(page)
            continue
        if planned <= box.capacity(previous.number):
            # The page folds into the one before it: its number becomes that page's, and `verified`
            # says whether this candidate was the page the browser drew.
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
                        "candidate": candidate,
                        "planned_px": round(planned, 1),
                        "measured_px": None if rendered is None else round(rendered, 1),
                        "box_px": round(box.page_h, 1),
                        "verified": rendered is not None,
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
        findings.append(
            _thin(page, kinds, share, "it does not fit into the page before it", short="accidental")
        )
        rebuilt.append(page)
    # A page's new number is its place in the rebuilt set; a removed page keeps the number its
    # record names. One map for every finding that names a page: `image-heavy` phone once recorded
    # a continuation 16 -> 17 on 18 -> 19, and the plan found the paragraph on neither.
    renumber: dict[int, int] = {page.number: index + 1 for index, page in enumerate(rebuilt)}
    # Renumber after folding or holding. `replace` reads the fields from the one definition of
    # the page, so a field added later cannot be dropped here by a hand-written constructor.
    numbered = [replace(page, number=index + 1) for index, page in enumerate(rebuilt)]
    return PageFit(tuple(numbered), renumbered(findings, renumber))
