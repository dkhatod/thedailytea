"""A plugin's body blocks as contract blocks, and the two facts the set decides.

A plugin emits the closed block set of `app/plugins/blocks.py` (ADR-0010):
paragraph, heading, quote, list, image, code. The contract's `BodyBlock` is that
set with its own refusals, so the mapping is a rename, not a rule. Two rules are
not a rename and live here:

- **`text_extent`** — whether the stored body is the whole text, an excerpt of a
  longer one, or absent. Three facts decide it, and the source states them: a
  body with words is `full` unless the source proved it is withholding text
  (Substack's `paywall.body`), a body with no words but a summary is `excerpt`
  (the source's own card copy is not the article), and neither is `none`.
  Measured on the corpus: rss 27/27 items have a body, youtube 16 of 21, anilist
  1 of 2, so "an RSS item is always an excerpt" would demote 27 real articles.
- **`deck`** — the source's summary, kept only when it says something the body
  does not already print. YouTube builds its summary *from* the first paragraph
  and RSS's summary is that paragraph 23 times in 27, so a deck printed beside
  the body repeats it (DK0368 report, fact 5).

- **feed chrome** — a paragraph that is only a link label ("Comments", "Read full
  article") is the feed's navigation, not the publisher's sentence, and it is
  removed with its label recorded (`facts.clean`, `contracts.facts.BodyEdit`).
- **a publisher's promotion** — a description's call to action, a plug, or a line
  of bare links is the publisher asking the reader to go elsewhere; it does not
  print (`facts.clean.promotion_kind`).
- **a repeated picture** — a body picture that is the item's own picture resized
  is the same photograph twice on two pages, so the body copy goes and the record
  says so (`clean.same_picture`).

An unknown block kind or a block that cannot satisfy the contract raises
`FactsError`: a closed set that drifted must not lose a block's words quietly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

from app.curated.contracts.facts import BlockKind, BodyBlock, BodyEditKind, Picture, TextExtent

from .clean import chrome_kind, promotion_kind, prose, same_picture
from .pictures import is_beacon, sized
from .types import FactsError
from .words import block_words

#: The block kinds a plugin may emit (ADR-0010), and the fields each one needs.
_KINDS: dict[str, tuple[str, ...]] = {
    "paragraph": ("text",),
    "heading": ("text",),
    "quote": ("text",),
    "list": ("items",),
    "image": ("url",),
    "code": ("text",),
}

#: The text a block prints, for the comparison a deck needs.
_PROSE = frozenset({"paragraph", "heading", "quote", "code"})


@dataclass(frozen=True)
class Body:
    """A payload's body: its blocks, the chrome it dropped, and what it withholds.

    `edits` is every removal, as the kind the record states and the words removed,
    so the removal is a fact a reader of the record can see
    (`contracts.facts.BodyEdit`). `withholds` is the one thing the removed labels
    can prove: a body that ends in "Read full article" is not the article,
    whatever the source calls it.
    """

    blocks: list[BodyBlock]
    edits: tuple[tuple[BodyEditKind, str], ...] = ()
    withholds: bool = False


def cleaned(raw: object, *, lead: str | None = None) -> Body:
    """The payload's body as contract blocks, without what the publisher wrapped in it.

    `lead` is the item's own picture address, so a body picture that is that picture
    resized is dropped as a repeat.
    """
    if not isinstance(raw, list):
        return Body(blocks=[])
    blocks: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    withholds = False
    for entry in raw:
        block = _one_block(entry)
        if block is None:
            continue
        if block.kind == "image":
            address = block.picture.url if block.picture is not None else None
            if lead and address and same_picture(address, lead):
                edits.append(("duplicate_picture", address))
                continue
            if block.picture is not None and is_beacon(
                block.picture.url, width=block.picture.px_w, height=block.picture.px_h
            ):
                edits.append(("beacon", address or ""))
                continue
            blocks.append(block)
            continue
        kind = _removal(block)
        if kind is None:
            blocks.append(block)
            continue
        edits.append((kind, block.text))
        withholds = withholds or (kind == "chrome" and chrome_kind(block.text) == "continue")
    return Body(blocks=blocks, edits=tuple(edits), withholds=withholds)


def _removal(block: BodyBlock) -> BodyEditKind | None:
    """Why this paragraph does not print, or `None` when it is the publisher's prose."""
    if block.kind != "paragraph":
        return None
    if chrome_kind(block.text) is not None:
        return "chrome"
    return promotion_kind(block.text)


def extent(body: Body, summary: str, *, whole: bool | None) -> TextExtent:
    """How much of the item the stored text is (`contracts.facts.TextExtent`).

    Three facts decide it, and the source states them: a body that says it
    withheld text is an excerpt however many words it kept, a body the payload
    cannot vouch for is an excerpt (`whole` is `False`), and a body with no words
    but a summary is an excerpt too (the source's card copy is not the article).
    """
    words = sum(block.words or 0 for block in body.blocks)
    if words:
        return "excerpt" if whole is False or body.withholds else "full"
    return "excerpt" if summary.strip() else "none"


def deck(summary: str, blocks: list[BodyBlock]) -> str | None:
    """The source's summary, when the body does not already open with it."""
    text = " ".join(prose(summary).split())
    if not text:
        return None
    opening = _opening(blocks)
    if opening and (opening.startswith(text) or text.startswith(opening)):
        return None
    return text


def summary_of(payload: Any) -> str:
    """`payload.summary` as a string: the source's own card copy, or nothing."""
    value = payload.get("summary") if isinstance(payload, dict) else None
    return value if isinstance(value, str) else ""


def _opening(blocks: list[BodyBlock]) -> str:
    """The first words the body prints, normalised the way a deck is."""
    for block in blocks:
        if block.kind in _PROSE and block.text.strip():
            return " ".join(block.text.split())
        if block.kind == "list" and block.items:
            return " ".join(" ".join(block.items).split())
    return ""


def _one_block(entry: object) -> BodyBlock | None:
    """One source block as a contract block, or `None` for a block with no words."""
    if not isinstance(entry, dict):
        raise FactsError("a body block is not an object")
    name = entry.get("kind")
    if not isinstance(name, str) or name not in _KINDS:
        raise FactsError(f"a body block kind the contract does not carry: {name!r}")
    kind = cast(BlockKind, name)
    for field_name in _KINDS[kind]:
        if not entry.get(field_name):
            return None
    if kind == "image":
        picture = _picture(entry)
        if picture is None:
            return None
        return BodyBlock(kind=kind, picture=picture, words=0)
    text = prose(entry["text"]) if isinstance(entry.get("text"), str) else entry.get("text")
    items = [prose(str(item)) for item in entry["items"]] if kind == "list" else []
    words = block_words(kind, text if isinstance(text, str) else None, items)
    if words == 0:
        return None
    if kind == "list":
        return BodyBlock(kind=kind, items=items, words=words)
    block: dict[str, Any] = {"kind": kind, "text": text, "words": words}
    if kind == "heading":
        level = entry.get("level")
        block["level"] = level if isinstance(level, int) and 1 <= level <= 6 else 3
    return BodyBlock(**block)


def _picture(entry: dict[str, Any]) -> Picture | None:
    """A body picture, sized only where its URL states a size, its caption made printable."""
    return sized(
        url=entry.get("url"),
        width=entry.get("width"),
        height=entry.get("height"),
    )
