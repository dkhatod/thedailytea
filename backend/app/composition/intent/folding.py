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

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from app.composition.intent.geometry import PageBox
from app.composition.intent.identity import asset_identity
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


def text_digest(text: str | None) -> str:
    """What a block's words are, as a short stable string. Whitespace is not content.

    A paragraph re-wrapped in the editor prints the same page, so runs of whitespace are collapsed
    before the hash and the bytes are not hashed. Both ends hash the same source text with this
    one function: a second implementation is how a key stops matching its own producer.
    """
    normalised = " ".join((text or "").split())
    return hashlib.sha256(normalised.encode()).hexdigest()[:16]


def block_digest(row: Mapping[str, Any]) -> str:
    """What one source block prints: its words, or the picture it is.

    A picture has no words to hash and its height comes from the asset, so its digest is
    `asset_identity` — the same reading the repeat rule and the shape store use, so one picture is
    one digest in every key it appears in.
    """
    if str(row.get("kind") or "") == "image":
        url = str(row.get("url") or "")
        # A picture with no URL names no asset, so its own row is all there is to identify it.
        return (
            asset_identity(url)
            if url
            else text_digest(json.dumps(row, sort_keys=True, default=str))
        )
    return text_digest(row.get("text"))


@dataclass(frozen=True, kw_only=True)
class PageIdentity:
    """One page stated as it will print: the material, the sheet, and what the page adds to it.

    `candidate_key` once hashed sorted block indices and the box, and that is not an identity. A
    paragraph edited in place keeps its index and its box; a continued paragraph prints a
    different amount of text on each page; a pull quote costs height the source block does not; a
    front page carries an opener and note rows where a reading page carries a cue. So a height
    filed under an index key could be the height of *another page*, and it then either vouched for
    a merge (`verified: true`) or vetoed one (Q47 #1).

    A field belongs here when it decides the printed height **and** the pass that decides the fold
    can state it before the fold. Deliberately absent, with the reason:

    * the **folio** number and the **cue destinations** — the fold renumbers pages, so a number it
      moves is an output of the decision, not an input to it;
    * the close page's **held list** — a close page never folds, because it has no page before it
      inside the fold's reach.

    The page's **head, deck and byline** belong here after all, and they come from the **previous**
    page (Q61 #3, Q68). The old note said a page borrows its head "from the piece that owns it,
    chosen from the page the fold would create", and that is true of a page the fold *creates* and
    false of a page a fold *merges*: the merged sheet keeps the previous page's beginning, so the
    piece whose words open it is the previous page's piece and the head stays that piece's. Binding
    it from the previous page is therefore the only honest source; `merged_with` does exactly that.
    One case cannot be bound and says so: a previous page that puts no body row on the sheet does
    not open it, the joined page's first row does, and the head could then be the incoming piece's.
    That candidate is `unverified` with the field named (`earn_pages`), never matched on a guess.

    `blocks` pairs each index with a digest of what it prints, `fragments` names a continued
    paragraph's half and the line the renderer cuts at, `devices` the display repeats the page
    carries, `furniture` the rows it prints around the body (an opener, a cue, note rows), `head`
    the three text digests it prints above the body (title, deck, byline — in that order, so a
    digest cannot move between fields) and `box` the sheet and the geometry that decide what a
    block costs. `stubs` names the rows a
    front page prints as notes; it is a derivation, not a bound field, because the printed fact
    is the count in `furniture` and the key binds that. A fold needs the indices because the
    merged sheet's count is the surviving rows', and a stub that was body on a reading page is a
    note once it prints on the front.

    What a **merged** page prints is not the union of its two pages' furniture: the fold keeps the
    previous page's beginning and puts the joined page's rows underneath, so the previous page's
    opener and cue-in print, the joined page's do not, a cue-out prints only when the surviving
    fragments still leave the sheet mid-continuation, and the note rows are the merged sheet's
    own. `merged_with` states that page.
    """

    blocks: tuple[tuple[int, str], ...]
    role: str
    box: Mapping[str, Any]
    fragments: tuple[tuple[int, int, int], ...] = ()
    devices: tuple[str, ...] = ()
    furniture: tuple[str, ...] = ()
    head: tuple[str, ...] = ()
    stubs: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        """Name the page in one order, whatever order the caller knew it in.

        A plan walked backwards and a DOM walked forwards hold the same page, and a key that
        depends on which one wrote the tuple would change between two passes. The dataclass is
        frozen, so the sorted tuples are set through `object.__setattr__`.
        """
        for name in ("blocks", "fragments", "devices", "furniture", "stubs"):
            object.__setattr__(self, name, tuple(sorted(set(getattr(self, name)))))

    def merged_with(self, other: PageIdentity) -> PageIdentity:
        """The page a fold would print: both pages' material on one sheet.

        The role, the box and the beginning are the **previous** page's, because that is the sheet
        that survives: its first row, its opener and its number stay, and the folded page's rows
        join it underneath. So the furniture of the sheet is not the union of the two pages':

        * the previous page's **opener** prints, because the sheet begins where that page began;
          the joined page's opener does not, because its first row no longer starts a page;
        * the previous page's **cue-in** prints, because its first row is still the sheet's first
          row; the joined page's cue-in does not, because the paragraph it names no longer starts
          a page;
        * a **cue-out** prints when the sheet ends mid-continuation, which is a fact about the
          fragments that survive the merge, not about either page's flags: a continuation whose
          two halves now print on this one sheet is not a continuation;
        * the **note rows** are the rows that print on this sheet, so the count comes from the
          surviving stub rows and the sheet's own role — a stub that was body on a reading page
          is a note once it prints on the front page.

        A union over-states the sheet, and an over-stated key is not a harmless miss: it is a
        witness that names a page nobody drew, so a fold that prints correctly can never match a
        measurement (Q47 #1, Q48 addendum). The key states what the sheet prints or it says
        nothing.

        The **head** stays the previous page's for the same reason the opener does: the sheet
        begins where that page began, so the same piece's words print above the body. Taking it
        from `other` would state the incoming piece's title, which this sheet does not print
        (Q61 #3).
        """
        fragments = _surviving_fragments(self.fragments, other.fragments)
        stubs = self.stubs + other.stubs
        furniture = set()
        if "opener" in self.furniture:
            furniture.add("opener")
        if "cue-in" in self.furniture:
            furniture.add("cue-in")
        if any(half == 0 for _block, half, _cut in fragments):
            furniture.add("cue-out")
        if self.role == "front" and stubs:
            furniture.add(f"notes:{len(set(stubs))}")
        return PageIdentity(
            blocks=self.blocks + other.blocks,
            role=self.role,
            box=self.box,
            fragments=fragments,
            devices=self.devices + other.devices,
            furniture=tuple(furniture),
            head=self.head,
            stubs=stubs,
        )


def _surviving_fragments(
    before: Sequence[tuple[int, int, int]], after: Sequence[tuple[int, int, int]]
) -> tuple[tuple[int, int, int], ...]:
    """The continuation fragments that remain fragments once both pages print on one sheet.

    A block continued by a page break prints as two halves on two pages: `(block, 0, cut)` where it
    begins and `(block, 1, cut)` where it ends. The merge brings both halves onto one page, so that
    block prints as one piece and neither half is a fragment. A block with only one half here is
    still continued across the sheet's edge, and its half keeps its cut line.
    """
    halves: dict[int, set[int]] = {}
    cuts: dict[tuple[int, int], int] = {}
    for block, half, cut in (*before, *after):
        halves.setdefault(block, set()).add(half)
        cuts[(block, half)] = cut
    return tuple(
        (block, half, cuts[(block, half)])
        for block, found in sorted(halves.items())
        if len(found) == 1
        for half in sorted(found)
    )


def head_digests(title: str, deck: str, byline: str, *, continued: bool) -> tuple[str, str, str]:
    """What a page prints above its body, as three text digests: title, deck, byline, in order.

    All three print where the page **opens** the piece, and none of them print on a page that
    continues it: the running head in the page box already names the story, and printing the
    display head again is the same words twice (`slice.js`'s `region.continued`; `plan.py` blanks
    the title on a page whose piece began earlier). The rule lives here because both ends must
    state the head the same way or the key stops matching its own producer — one line, and a
    second copy of it is where a key starts disagreeing with its producer.

    A page that prints no head states three digests of an empty text. That is a fact about the
    page, not a substitute for a field nobody could read.
    """
    return (
        text_digest("" if continued else title),
        text_digest("" if continued else deck),
        text_digest("" if continued else byline),
    )
    return (
        text_digest(title),
        text_digest("" if continued else deck),
        text_digest("" if continued else byline),
    )


def candidate_key(candidate: PageIdentity) -> str:
    """One identity for one page as it would print: the hash a measurement is filed under.

    The key binds what decides the rendered height and nothing the fold itself changes (see
    `PageIdentity` for the field list, and for what is left out with the reason). It is
    deterministic on purpose — sorted fields, sorted keys, no clock, no counter — because a key
    that changes between two derivations of the same page is as useless as one that never changes:
    a genuine fold could then never be verified.

    A folio is not an identity: that number may hold different blocks in the next plan. This module
    owns the key because it defines what a candidate is, and the measured round imports it to key
    the pages the browser drew, so there is one notion of a candidate and not two.

    `stubs` is deliberately **not** hashed: it is how the merge derives the front page's note
    count, and `furniture` binds the count that prints. Two pages that print the same rows at the
    same heights are one page, whichever of those rows the merge needed the indices of. `head` is
    hashed: the words above the body cost lines, and two pages whose titles differ print at two
    heights.
    """
    body = {
        "blocks": [list(row) for row in candidate.blocks],
        "fragments": [list(row) for row in candidate.fragments],
        "devices": list(candidate.devices),
        "role": candidate.role,
        "furniture": list(candidate.furniture),
        "head": list(candidate.head),
        "box": dict(candidate.box),
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def page_role(number: int) -> str:
    """A sheet's job: the first page is the front, and every page after it reads.

    One home. `contract.py` names the `Page` role with this, the plan prints it, and a fold's
    identity binds it: a front page's furniture reserve and a reading page's differ by 204px, so
    the same blocks are not the same page on the two.
    """
    return "front" if number == 1 else "reading"


def stated_pages(
    pages: PageFit,
    *,
    body: Sequence[Mapping[str, Any]],
    starts: frozenset[int],
    box: PageBox,
    head: tuple[str, str, str] = ("", "", ""),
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

    `head` is the material's own head — title, deck, byline — and `head_digests` decides which of
    the three a page prints. It is one statement per material rather than one per page because
    that is how the plan draws it: every page of the slice is cut from the lead item, whose head is
    always these words. A page that prints a head of its own under another rule would state this
    one and be caught by the producer's comparison with the drawing, which is a refusal and never
    a wrong match.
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
        role = page_role(page.number)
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
            head=head_digests(*head, continued=role != "front"),
            stubs=stubs,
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
) -> PageIdentity | None:
    """The page this merge would print, or None when the caller has not stated both pages.

    Both must be stated. A page built from what one end can guess is the indices page again, and
    an indices key has already vouched for the wrong page. None is not a fallback: it is the
    absence of an identity, so nothing can be looked up and nothing can be verified or vetoed.
    """
    began, joined = stated.get(previous.number), stated.get(page.number)
    if began is None or joined is None:
        return None
    return began.merged_with(joined)


def _owner(owner: Mapping[int, tuple[str, str, str | None]], block: int) -> tuple[str, str]:
    """(story, kind) of the story a block belongs to. No row is not a story."""
    row = owner.get(block)
    return (str(row[0]), str(row[1] or "")) if row else ("", "")


def _prints(page: Fitted) -> bool:
    """Does this page put anything on paper? A folio with no row and no repeat is not paper."""
    return bool(page.blocks or page.repeats)


def _head_could_move(previous: Fitted) -> bool:
    """Would this fold change which piece the merged sheet prints its head for?

    A merged sheet keeps the previous page's head because that page's content still opens it. A
    previous page that puts no **body row** on the sheet (a sheet of repeats only) does not open
    it: the joined page's first row does, and if that row begins a piece the head belongs to the
    incoming piece. Nothing before the fold can say which, so the candidate has no identity
    (`_unverified` returns `head`). Q68.
    """
    return not previous.blocks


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
        capacity = box.capacity(page.number)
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
        merged = None if _head_could_move(previous) else _candidate(identities, previous, page)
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
                        "unverified": _unverified(
                            candidate, rendered, head_moved=_head_could_move(previous)
                        ),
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
