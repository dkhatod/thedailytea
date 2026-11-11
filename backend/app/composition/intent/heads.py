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

__all__ = ["deck_printed", "head_digests", "head_words", "page_heads", "text_digest"]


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


def page_heads(
    pages: Any,
    *,
    body: Sequence[Mapping[str, Any]],
    piece_of: Callable[[Sequence[int]], Any],
    runs_of: Callable[[Sequence[int]], Sequence[tuple[int, int]]],
    deck_of: Callable[[Any], str],
    roles: Sequence[str],
    byline: str,
) -> dict[int, tuple[bool, tuple[str, str, str]]]:
    """Each cut page's head, and whether it begins the piece it prints: `(opens, words)`.

    Before a single page is folded, and before a role is revalidated: the words a page prints do not
    depend on how the fold numbers it or on what a role revalidation later decides. `piece_of`,
    `runs_of` and `deck_of` are the contract's own derivation of what a page opens, what it holds
    and which of the material's words it has already printed as a note, so this module owns the head
    rule and none of the page's material facts.
    """
    from app.composition.intent.cues import prints_piece

    found: dict[int, tuple[bool, tuple[str, str, str]]] = {}
    earlier: list[Sequence[tuple[int, int]]] = []
    for page in pages.pages:
        piece = piece_of(page.blocks)
        begins = piece is not None and not any(
            prints_piece(prior, piece, body) for prior in earlier
        )
        earlier.append(runs_of(page.blocks))
        found[page.number] = (
            begins,
            head_words(
                "" if piece is None else own_title(piece),
                deck_of(page),
                byline,
                opens=begins,
                lead=role_for(page.number, roles) == "front",
            ),
        )
    return found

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


def deck_printed(page: Any, *, body: Sequence[Mapping[str, Any]], deck: str) -> str:
    """The deck this page prints: the item's, unless the page already says that sentence itself.

    A deck the page prints as a note is not printed twice: the note keeps its place in the reading
    flow, the deck gives way, and the contract records the collapse (`deck.repeated-in-note`). One
    rule for "these are the same sentence" — `prints_the_deck` — over the blocks this page prints.
    """
    if any(
        prints_the_deck(deck, body[index].get("kind"), body[index].get("text"))
        for index in page.blocks
        if 0 <= index < len(body)
    ):
        return ""
    return deck
