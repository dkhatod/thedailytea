"""What a page prints above its body: the three lines, and which page's words they are.

`slice.js` draws a page's head from the region the plan states: the **title** wherever a row opens
a piece, the **deck** and **byline** only on the region the page calls the lead
(`!region.continued`). This module is the one statement of that rule, because three ends read it —
the contract states it on the page, the plan writes it into the region, and the key a measured
height is filed under states it (`folding.stated_pages`). A key that disagrees with its own
producer refuses every page it was meant to bind, which is a lost verification, not a harmless miss
(Q47 #1).

**Not the edition's head.** A page states the head of the piece **it** opens — the segment it is
named for (`contract.Page.segment`) — and a page that opens nothing prints none of the three. The
earlier rule handed every page the lead item's three words and decided only whether to suppress
them, which was true while a page could never open a second piece; it is false as soon as one can
(`long-read` page 7 opens the second story, and a sheet folded over two of its pages states that
piece's head, not the lead's).

**Nothing keys on the page number.** `role` decides the lead region, exactly as the plan's own
`region.role` does; the page that opens the paper is the page the sequence and the contract name,
and with a planned sequence it is not always number one.
"""
from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from app.composition.intent.furniture import role_for
from app.composition.intent.segments import own_title

__all__ = [
    "deck_printed",
    "head_digests",
    "head_rule",
    "head_words",
    "page_head_at",
    "page_heads",
    "printed_head",
    "prints_the_deck",
    "text_digest",
]


def text_digest(text: str | None) -> str:
    """What a piece of text is, as a short stable string. Whitespace is not content.

    A paragraph re-wrapped in the editor prints the same page, so runs of whitespace are collapsed
    before the hash and the bytes are not hashed. Both ends hash the same source text with this
    one function: a second implementation is how a key stops matching its own producer.
    """
    normalised = " ".join((text or "").split())
    return hashlib.sha256(normalised.encode()).hexdigest()[:16]


def head_words(
    title: str, deck: str, byline: str, *, opens: bool, lead: bool
) -> tuple[str, str, str]:
    """The three lines this page prints above its body, as text.

    `opens` — the page begins the piece it prints, so its own title prints above the body. A
    continuation prints no title: the running head in the box already names the story, and printing
    the display head again is the same words twice.

    `lead` — the page is the one region the renderer draws a deck and a byline for. Those two are
    the *item's* words rather than the page's: they name the story the reader is being introduced
    to, so they print on the page that introduces it and nowhere else.
    """
    return (
        title if opens else "",
        deck if lead and opens else "",
        byline if lead and opens else "",
    )


def head_digests(title: str, deck: str, byline: str) -> tuple[str, str, str]:
    """Three text digests of the words a page prints, in the order the key states them.

    The words, already decided: this function does not know whether a title belongs on the page, so
    a caller that hands it a title has said the page prints one (`head_words` is the rule). A page
    that prints no head states three digests of an empty text — a fact about the page, not a
    substitute for a field nobody could read.
    """
    return (text_digest(title), text_digest(deck), text_digest(byline))


def page_head_at(
    blocks: Sequence[int],
    *,
    opens: bool,
    lead: bool,
    body: Sequence[Mapping[str, Any]],
    piece: Any,
    deck: str,
    byline: str,
) -> tuple[str, str, str] | None:
    """The three lines a page holding `blocks` prints, or None when its head cannot be stated.

    A head is a fact about the **blocks the page holds** — its piece, its opener, and whether a row
    it prints already says the deck — so it is computed for the page that prints it and never
    carried over from a page that held other blocks (Q108 §1). `None` is the one case a caller
    must not paper over: a page whose piece cannot be named has no head to state, and the fold
    records `unverified: head` rather than keeping the head it had.
    """
    if piece is None:
        return None
    return head_words(
        own_title(piece),
        "" if deck_printed(blocks, body=body, deck=deck) else deck,
        byline,
        opens=opens,
        lead=lead,
    )


def printed_head(placements: Sequence[Any]) -> tuple[str, str, str]:
    """The three lines a page prints above its body, read from the placements it carries.

    A page can carry **two** pieces (`placement.opening_join`): its own continuation, which prints
    no head, and the next story's opening, which prints its title. The words above the page's body
    are the ones it opens with, so this reads the first placement that states a head — the page's
    own where it begins a piece, the handed opening where it does not.

    A placement states its head once (`Page.head` is its first placement's), and the browser reads
    the first head drawn on the sheet. A page that states none prints none: this returns three
    empty words rather than borrowing a head from the piece the page merely continues (Q108).

    **This layer does not bind the measured round on its own, and the next reader must not think it
    does.** `--measured` compares a page's head with the head the browser drew, and the page-side
    value is re-derived from the plan file by `plan_heads` in `scripts/slice/build.py`, which reads
    `regions[0]["blocks"]["title"]` — the page's **own** region, a bare continuation head on a
    mixed page. The browser reads the first `h2.head` **drawn** (`probe-dom.mjs`), which is the
    handed opening's title, because `slice.js` emits no `h2` for a region with no title. So the
    two ends disagree until `plan_heads` reads the first region that prints a title (the page row's
    `head`, which `plan.surface_plan` now states, is that same fact): `long-read` A4 page 6 refuses
    with `plan ['e3b0c442…']` against `drawn ['0fe238a1…']` and this module is not the fix for it
    (TASK-DK0347, `harness-local/questions.md`).
    """
    for placed in placements:
        if placed.opens and any(placed.head):
            return placed.head
    return ("", "", "")


def head_rule(
    *,
    body: Sequence[Mapping[str, Any]],
    piece_of: Callable[[Sequence[int]], Any],
    deck: str,
    byline: str,
) -> Callable[[Sequence[int], bool, bool], tuple[str, str, str] | None]:
    """The head rule, as a function of a page's blocks and nothing else.

    A page's number is not an input: the fold renumbers, and a head looked up by number is the
    removed page's (Q108 §1). The three inputs are the page's blocks, whether it opens the piece it
    prints, and whether it is the page that introduces the story; the material supplies the rest.

    `piece_of` is the caller's own derivation of what piece a set of blocks opens.
    """

    def at(blocks: Sequence[int], opens: bool, lead: bool) -> tuple[str, str, str] | None:
        return page_head_at(
            blocks,
            opens=opens,
            lead=lead,
            body=body,
            piece=piece_of(blocks),
            deck=deck,
            byline=byline,
        )

    return at


def page_heads(
    pages: Sequence[Any],
    *,
    rule: Callable[[Sequence[int], bool, bool], tuple[str, str, str] | None],
    piece_of: Callable[[Sequence[int]], Any],
    runs_of: Callable[[Sequence[int]], Sequence[tuple[int, int]]],
    body: Sequence[Mapping[str, Any]],
    roles: Sequence[str],
) -> dict[int, tuple[bool, tuple[str, str, str]]]:
    """Each page's head and whether it begins the piece it prints, for the pages given.

    Run over the pages that will print — the folded ones — because a head is a fact about the blocks
    a page holds. The cut pages are stated first only so a fold candidate has something to start
    from; `PageIdentity.merged_with` recomputes the head over the merged blocks (Q108 §2).
    """
    from app.composition.intent.cues import prints_piece

    found: dict[int, tuple[bool, tuple[str, str, str]]] = {}
    earlier: list[Sequence[tuple[int, int]]] = []
    for page in pages:
        piece = piece_of(page.blocks)
        begins = piece is not None and not any(
            prints_piece(prior, piece, body) for prior in earlier
        )
        earlier.append(runs_of(page.blocks))
        lead = role_for(page.number, roles) == "front"
        found[page.number] = (begins, rule(page.blocks, begins, lead) or ("", "", ""))
    return found


def deck_printed(blocks: Sequence[int], *, body: Sequence[Mapping[str, Any]], deck: str) -> bool:
    """Does this page already print the deck's sentence as one of its own rows?

    A deck the page prints as a note is not printed twice: the note keeps its place in the reading
    flow, the deck gives way, and the contract records the collapse (`deck.repeated-in-note`). One
    rule for "these are the same sentence" — `prints_the_deck` — over the blocks the page **holds**,
    so a fold that brings the sentence onto the page suppresses the deck on the merged material
    (Q108 §2).
    """
    return any(
        prints_the_deck(deck, body[index].get("kind"), body[index].get("text"))
        for index in blocks
        if 0 <= index < len(body)
    )


#: A deck can be a sentence the body already prints. `image-heavy`'s deck is a promo run that also
#: sits as the front page's first paragraph, so the same words would print twice on one page: once
#: as the story's subtitle and once as a credit line. It is a credit line, not a deck; the note
#: prints and the deck does not, which is the collapse `deck.repeated-in-note` records.
DECK_KINDS: Final[tuple[str, ...]] = ("paragraph", "heading")


def prints_the_deck(deck: str, kind: Any, text: Any) -> bool:
    """Does this body row print the deck's sentence, word for word?"""
    if str(kind or "") not in DECK_KINDS:
        return False
    wanted = " ".join(str(deck or "").split()).casefold()
    printed = " ".join(str(text or "").split()).casefold()
    return bool(wanted) and printed == wanted
