"""Earning a sheet: which pages survive, and which of them are short.

`pagination.py` places blocks by capacity; this module decides what the paper does with what it
placed. It is the one home for the fold pass (`earn_pages`), for the two words that describe a
short page, and for **what a fold candidate is** (`PageIdentity`, `candidate_key`), so a page that
is short carries a reason, a page that could move is not stranded, and a rendered height can only
be matched to the page it measured. It is a module because `pagination.py` was two jobs — placing
blocks, and deciding which sheets earn their paper — at 1,100 lines against a 700-line ceiling.
The tests were the oracle for the move: not one of them changed.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.furniture import role_for
from app.composition.intent.geometry import PageBox
from app.composition.intent.heads import head_digests

# Re-exported: `text_digest` was importable from here before the identity moved to its own
# module, and every existing import path keeps working.
from app.composition.intent.heads import text_digest as text_digest
from app.composition.intent.page_identity import (
    HeadUnstated,
    PageIdentity,
    block_digest,
    candidate_key,
)
from app.composition.intent.page_records import merged_repeats_from
from app.composition.intent.pagination import (
    PAGE_FIT_TOLERANCE_PX,
    Fitted,
    PageFit,
    is_stub,
    relocated,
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


def stated_pages(
    pages: PageFit,
    *,
    body: Sequence[Mapping[str, Any]],
    starts: frozenset[int],
    box: PageBox,
    heads: Mapping[int, tuple[bool, tuple[str, str, str]]] | None = None,
    head: tuple[str, str, str] = ("", "", ""),
    head_of: Callable[[Sequence[int], bool, bool], tuple[str, str, str] | None] | None = None,
    roles: Sequence[str] = (),
) -> dict[int, PageIdentity]:
    """State every page as it will print, keyed by number, so a height can be bound to it.

    This is the fold's own reading of the plan, taken before the fold decides anything, and it is
    the only place these facts are assembled. `paragraph.continued` names a continued paragraph's
    line cut and its two pages; `starts` names the blocks that begin a piece, and a page that
    begins with one prints an opener; a stub printed on the front page is a note row, not body
    (`pagination.is_stub`).

    The continuation's **two pages** are read from the pages, not from the record, through the one
    rule for where a block prints (`pagination.relocated`): a boundary split moves one half of a
    paragraph, and `image-heavy`'s phone record still said 16 -> 17 after block 38 moved to 18, so
    a cue landed on a page holding block 30. A pair the pages do not print states no cue and no
    fragment. The **cut line** is still read from the record, because the record is its only home.

        A cue's **kind** is read from the same continuation record, because the record is the
        only cue fact that exists before the fold runs: the destination is an output the fold
        moves. A page whose cue comes from a jump rather than a split paragraph may therefore not
        match, which costs a verification and never grants one.

    **The head is the page's own words.** `heads` states, per page, the three lines that page prints
    above its body — the piece it opens, not the edition's lead (`heads.head_words` is the rule, and
    the contract computes it once). A page missing from `heads` prints no head; `head` is the flat
    form for a caller stating one material that is one piece. Passing the lead's words for every
    page was the rule this replaces: a page that opens a different piece then states a head nobody
    prints, and the fold either refuses it (`head`) or matches a page it should not (Q103 §2).
    """
    digests = {index: block_digest(row) for index, row in enumerate(body)}
    holds = {page.number: set(page.blocks) for page in pages.pages}
    fragments: dict[int, list[tuple[int, int, int]]] = {}
    cues: dict[int, set[str]] = {}
    for record in relocated(pages.findings, pages.pages):
        if record.code != "paragraph.continued":
            continue
        block = int(record.params["block"])
        began = int(record.params["from_page"])
        ends = int(record.params["to_page"])
        if block not in holds.get(began, ()) or block not in holds.get(ends, ()):
            continue
        cut = int(record.params.get("split_after_lines") or 0)
        fragments.setdefault(began, []).append((block, 0, cut))
        fragments.setdefault(ends, []).append((block, 1, cut))
        cues.setdefault(began, set()).add("cue-out")
        cues.setdefault(ends, set()).add("cue-in")
    stated: dict[int, PageIdentity] = {}
    for page in pages.pages:
        role = role_for(page.number, roles)
        stubs = tuple(block for block in page.blocks if _is_stub(body, block))
        furniture = set(cues.get(page.number, ()))
        if page.blocks and page.blocks[0] in starts:
            furniture.add("opener")
        if role == "front" and stubs:
            furniture.add(f"notes:{len(stubs)}")
        stated[page.number] = PageIdentity(
            blocks=tuple((block, digests.get(block, "")) for block in page.blocks),
            role=role,
            box=box.as_dict(),
            fragments=tuple(fragments.get(page.number, ())),
            devices=tuple(name for name, _height in page.repeats),
            furniture=tuple(furniture),
            head=head_digests(*((heads or {}).get(page.number, (False, head))[1])),
            stubs=stubs,
            opens=(heads or {}).get(page.number, (False, head))[0],
            head_of=head_of,
        )
    return stated


def _is_stub(body: Sequence[Mapping[str, Any]], block: int) -> bool:
    """Would this block print as a note row on a front page? `pagination.stub_kind` is the one
    rule for what a stub is: a disclosure, a credit, or a numeral. Only the front page prints its
    stubs as notes; a reading page prints the same rows as body."""
    if not 0 <= block < len(body):
        return False
    row = body[block]
    return is_stub(str(row.get("kind") or ""), row.get("text"))


def _unverified(
    candidate: str | None, rendered: float | None, *, head_moved: bool = False
) -> str | None:
    """Why this fold was not verified, as one of three codes, or None when it was.

    "Not identifiable" and "not measured" are different defects: the first says the seam is not
    wired, the second says the browser has not drawn this candidate yet. A reader who cannot tell
    them apart reads a missing measurement as a delivered one.

    `head` is the third: a fold whose previous page puts no body row on the sheet does not open it,
    the joined page's first row does, and if that row begins a piece the sheet's head is the
    incoming piece's. Nothing states which, so the candidate has no identity at all and the record
    names the field that could not be bound (Q68).
    """
    if head_moved:
        return "head"
    if rendered is not None:
        return None
    return "no-identity" if candidate is None else "no-measurement"


def _candidate(
    stated: Mapping[int, PageIdentity], previous: Fitted, page: Fitted
) -> tuple[PageIdentity | None, str | None]:
    """(the page this merge would print, why it cannot be stated).

    Both pages must be stated: a page built from what one end can guess is the indices page again,
    and an indices key has already vouched for the wrong page. None is not a fallback — it is the
    absence of an identity. The second value names the field to re-probe: `head` when the merged
    material states no head (Q108 §2).
    """
    began, joined = stated.get(previous.number), stated.get(page.number)
    if began is None or joined is None:
        return None, None
    try:
        return began.merged_with(joined), None
    except HeadUnstated:
        return None, "head"


def _owner(owner: Mapping[int, tuple[str, str, str | None]], block: int) -> tuple[str, str]:
    """(story, kind) of the story a block belongs to. No row is not a story."""
    row = owner.get(block)
    return (str(row[0]), str(row[1] or "")) if row else ("", "")


def _prints(page: Fitted) -> bool:
    """Does this page put anything on paper? A folio with no row and no repeat is not paper."""
    return bool(page.blocks or page.repeats)


def _head_could_move(previous: Fitted) -> bool:
    """Would this fold change which piece the merged sheet prints its head for?

    A sheet keeps the previous page's head because that page's content opens it — unless the
    previous page puts no **body row** on the sheet (a sheet of repeats only): then the joined
    page's first row opens it, and the head is the incoming piece's. Nothing before the fold can say
    which, so the candidate has no identity and the record says `head` (Q68).
    """
    return not previous.blocks


def _rejoined(
    previous: Fitted, page: Fitted, before: PageIdentity | None, after: PageIdentity | None
) -> frozenset[int]:
    """Blocks whose two halves are on the two pages a fold merges: one row on the one sheet.

    A continued paragraph prints half on one page and half on the next, and the paginator puts the
    block's index on both. Merging the pages without re-joining the halves lists that block twice
    in full — a duplication the reader meets, and one the fold created itself (`page.folded` into
    a page that then carries one story's paragraph twice: `long-read phone`, block 12 of `item-26`).
    `PageIdentity.merged_with` already drops those fragments from the merged **key**; this is the
    same fact applied to the rows the sheet prints, so the key and the page agree.

    The seam is the evidence, not a guess: the block is the previous page's last row and the folded
    page's first, which is what a continuation looks like on paper. When both pages state their
    fragments, they must also name the two halves; a stated pair that disagrees with the seam
    re-joins nothing, because two pages that each hold the whole block are the duplication this
    check exists to catch, not a split to repair.
    """
    if not previous.blocks or not page.blocks:
        return frozenset()
    seam = previous.blocks[-1]
    if page.blocks[0] != seam:
        return frozenset()
    if before is not None and after is not None:
        begins = {(block, half) for block, half, _cut in before.fragments}
        ends = {(block, half) for block, half, _cut in after.fragments}
        if (seam, 0) in begins and (seam, 1) in ends:
            return frozenset({seam})
        if (seam, 0) in begins or (seam, 1) in ends:
            return frozenset()
    return frozenset({seam})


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
    page_identities: Mapping[int, PageIdentity] | None = None,
    roles: Sequence[str] = (), offset: int = 0,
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
    evidence only for the page it measured, so the channel is keyed by `candidate_key` over the
    candidate's `PageIdentity` — its material, fragments, devices, role, furniture, head and box.
    The candidate is the page the fold **would print**, stated by `PageIdentity.merged_with` from
    the previous page and the joined one, so the joined page's opener, cue-in and head are not in
    the key. A
    match may only **refuse** a merge (Q42): a height over the box vetoes. No match records
    `verified: false` and says which kind of unverified it is. Both records carry the key, so a
    refusal is recognisable. `page_identities` is how a candidate gets a key at all: with no
    statement of what the merged page would print, there is nothing to look up, and the fold is
    decided on the planned heights it can see.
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
    # One statement per page, by number, and a page that folds updates its own: the entry for a
    # sheet is the material it now holds, never the material it held before the first fold.
    identities: dict[int, PageIdentity] = dict(page_identities or {})
    rebuilt: list[Fitted] = [pages[0]]
    for index, page in enumerate(pages[1:], start=2):
        capacity = furniture.room(box, offset + page.number, roles)
        share = page.used_px / capacity if capacity else 1.0
        if share >= MIN_PAGE_SHARE:
            rebuilt.append(page)
            continue
        previous = rebuilt[-1]
        pieces = {_owner(owner, block) for block in page.blocks}
        kinds = {kind for _, kind in pieces}
        stories = {story for story, _ in pieces}
        # A previous page that puts no body row on the sheet has no story to compare with, and
        # `_head_could_move` refuses the fold's identity below; reading its first block here would
        # be an index into an empty tuple.
        previous_story, _ = _owner(owner, previous.blocks[0]) if previous.blocks else ("", "")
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
        merged, head_unstated = (
            (None, "head") if _head_could_move(previous) else _candidate(identities, previous, page)
        )
        candidate = None if merged is None else candidate_key(merged)
        rendered = None if candidate is None else (rendered_pages or {}).get(candidate)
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
        if planned <= furniture.room(box, offset + previous.number, roles):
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
                        # A fold whose head cannot be stated for the merged material, or whose
                        # previous page puts no body row on the sheet, names the field rather than
                        # keeping a head it can no longer claim.
                        "unverified": head_unstated or _unverified(candidate, rendered),
                    },
                )
            )
            rejoined = _rejoined(
                previous, page, identities.get(previous.number), identities.get(page.number)
            )
            rebuilt[-1] = replace(
                previous,
                blocks=previous.blocks + tuple(
                    block for block in page.blocks if block not in rejoined
                ),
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
                repeats_from=merged_repeats_from(previous, page),
            )
            # The sheet now holds both pages' material, so its stated identity is the merged one:
            # a third thin page compared against it is compared against the page it has become,
            # not against the page it started as.
            if merged is not None:
                identities[previous.number] = merged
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
