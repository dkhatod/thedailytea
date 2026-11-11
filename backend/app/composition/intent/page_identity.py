"""One page stated as it will print, and the key a measurement is filed under.

`PageIdentity` is what a page **is** — its material, its fragments, its devices, its furniture, its
head, its box — and `merged_with` is what two pages become when a fold merges them. `candidate_key`
turns that into the hash a rendered height is filed under.

It lives here, apart from `folding.py`, because two different questions read it: *which pages fold*
(a decision about breaks) and *what a page prints* (what the probe measures and the plan draws). One
page as a key, in one module, so a field cannot be hashed by one reader and forgotten by the other.
`folding.py` re-exports these names: every existing import path still works.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.composition.intent.heads import head_digests, text_digest
from app.composition.intent.identity import asset_identity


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


class HeadUnstated(Exception):
    """A merged page states no head: `unverified: head`, never a retained one (Q108 §2)."""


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

    The page's **head** belongs here because it decides the height, and it is a fact about the page
    that prints it: the title of the piece the page opens, and the deck and byline only where the
    page introduces the story (`heads.head_words`). It is *not* the previous page's by inheritance —
    a merge can change which words print, because a row the joined page brings onto the sheet may
    already say the deck and the deck then gives way. So `merged_with` recomputes the head over the
    merged rows with the same rule, and returns `None` when the merged material cannot state one;
    `earn_pages` records `unverified: head` for that candidate rather than keeping a head it can no
    longer claim (Q108 §2). One other case cannot be bound: a previous page that puts no body row
    on the sheet does not open it, so the sheet's piece is the incoming page's and nothing states
    which — that candidate is `unverified: head` too (`_head_could_move`).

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
    #: Does this page begin the piece it prints? A merge keeps the previous page's answer, because
    #: the sheet begins where that page began.
    opens: bool = field(default=False, compare=False)
    #: The head rule (`heads.head_rule`), a function of a page's blocks, so a merge can state the
    #: head the **merged** sheet prints. Not in the key: how the words were derived is not what a
    #: height depends on.
    head_of: Callable[[Sequence[int], bool, bool], tuple[str, str, str] | None] | None = field(
        default=None, compare=False, repr=False
    )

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

        The **head** is recomputed for the merged material, because a merge can change which words
        print: a row the joined page brings onto the sheet may already say the deck, and the deck
        then gives way. Keeping the previous page's head would name a page nobody draws — a false
        `verified: true`, the one outcome the chain exists to prevent (Q108 §2). When the merged
        material cannot state its head this raises `HeadUnstated`, and the fold records
        `unverified: head` instead of falling back on the head it had.
        """
        fragments = _surviving_fragments(self.fragments, other.fragments)
        stubs = self.stubs + other.stubs
        rule = self.head_of or other.head_of
        head = self.head
        if rule is not None:
            stated = rule(
                tuple(block for block, _digest in self.blocks + other.blocks),
                self.opens,
                self.role == "front",
            )
            if stated is None:
                raise HeadUnstated(f"the merged material states no head for page {self.role}")
            head = head_digests(*stated)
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
            head=head,
            stubs=stubs,
            opens=self.opens,
            head_of=rule,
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


