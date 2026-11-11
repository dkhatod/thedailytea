"""Pass 1: what today's material is made of, said before any page is decided.

`docs/paper-stance-build.md` §1: for each item, the facts a stance decision and a banker
choice read. This module measures one item at a time, decides nothing about layout, and
generates nothing: a quotation is a **contiguous slice** of the item's own prose, and a figure
is a number that already occurs in it, kept with the clause it came from and the offsets of
both. No model is called and no file is read beyond the item handed in — the same item gives
the same profile on every machine and every run.

This module is the **only author** of "quotable" and "stated figure" (`harness-local/answers.md`,
Q79): a caller that wants a different bar passes parameters to `quotable_sentence`, never a copy
of the rule.

**What each field is for.** A field with no consumer is a field nobody reads, so it is not
here (`AGENTS.md`, "No field without a consumer").

| field | the decision that reads it |
|---|---|
| `id`, `title` | the page's identity and the critic's citation: which item a device came from |
| `kind` | the item's default look (`looks.DEFAULT_LOOKS`), so an album is not drawn as an article |
| `shape` | the page's move: a digest or a directory earns a ledger of counts, a subject one story |
| `blocks` | archetype earn (`MIN_PAGE_BLOCKS`), and the subhead banker's next-8-blocks rule |
| `words` | the stance: a long read is one subject held over pages, a short item is a brief |
| `headings` | the `subhead` banker's legal-when |
| `deck` | the deck slot under the headline (`contract.prints_the_deck`) |
| `printable_pictures` | the plate crop (aspect, measured or not), height (kind), caption |
| `refused_pictures` | the one picture no page can print: an image block that states no URL |
| `prose` | the surface every offset indexes: "block 18 says 412" is checkable against it |
| `quotation` | the `pull_quote` banker's legal-when: a quotable sentence exists on this page |
| `figures` | the `statistic` banker's legal-when, and `statless`: no number where one is stated |
| `refusal` | the archive: an item held with its `{kind, code, params}`, never dropped |
| `withheld` | why a device is missing, as a code and a count: "no pull quote" is a number |

**Nothing is suppressed for being unknown.** An item is refused only when it has nothing to
print at all — no words and no picture (`item/nothing-to-print`). A picture whose dimensions
cannot be read is **still a picture the item carries**: the profile records `aspect = None` and
`aspect_source = "unmeasured"` beside the ones it could read, and the drawing side prints it in
the stance's fallback box with its own `picture/aspect-defaulted` reason. An unreadable aspect is
an absence of our knowledge, not evidence about the picture, and the standing rule is print
unless there is evidence to exclude (`docs/adr/0066`, `docs/adr/0075`; `harness-local/answers.md`,
Q80). A device below its bar is refused by name, and the page takes another device or ends short
with a reason: air is honest, a weak quote is a claim about the story.

The salience rule for a figure is the contract's, imported rather than re-derived: a second
copy of "which numbers count" would be fixed once and wrong once (`AGENTS.md`, rule 4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.contract import prints_the_deck
from app.composition.intent.devices import NUMBER, has_substance, justify, meaning
from app.composition.intent.dividers import divider_evidence
from app.composition.intent.quotation import (
    QUOTATION,
    QUOTE_WINDOW,
    Cut,
    Quotation,
    quotable_sentence,
    quotation_of,
    sentence_spans,
    squash,
)
from app.composition.intent.segments import is_substantive
from app.composition.intent.terms import Reason, identity_of
from app.composition.items import text_or_none
from app.composition.measure import item_blocks, item_text
from app.composition.page_bounds import image_size

__all__ = [
    "DIGEST_MAX_PARAGRAPH_WORDS",
    "DIGEST_MIN_LIST_ENTRIES",
    "DIRECTORY_MAX_PARAGRAPH_WORDS",
    "DIRECTORY_MIN_HEADINGS",
    "PROSE_KINDS",
    "QUOTATION",
    "QUOTE_WINDOW",
    "SHAPES",
    "Figure",
    "MaterialProfile",
    "Picture",
    "Quotation",
    "Shape",
    "profile_item",
    "profile_material",
    "quotable_sentence",
]

#: The block kinds a quotation and a figure may be lifted from. A `quote` block is left out on
#: purpose: the source already emphasises it, so pulling it again would print one sentence twice
#: on one page (`body.duplicated`).
PROSE_KINDS: Final[tuple[str, ...]] = ("paragraph",)

#: The three shapes. A consumer compares against these words, not against a count.
SINGLE: Final[str] = "single-subject"
DIGEST: Final[str] = "digest"
DIRECTORY: Final[str] = "directory"
SHAPES: Final[tuple[str, ...]] = (SINGLE, DIGEST, DIRECTORY)

#: A directory is many entries of one line each. `Meetups Everywhere 2026: Times & Places`
#: states 290 headings over 1287 paragraphs of 8.2 words; the headed stories in the same corpus
#: (`harness-local/freeze/*/material.json`) carry five headings at most over paragraphs of 37
#: words or more. Both thresholds sit between the two groups with room to spare.
DIRECTORY_MIN_HEADINGS: Final[int] = 5
DIRECTORY_MAX_PARAGRAPH_WORDS: Final[float] = 25.0

#: A digest hands the reader several things in a row. The corpus's roundups carry 4, 4, 5 and 6
#: list entries at 12-40 words per paragraph; the long-form pieces that happen to hold a list
#: carry 3 at 58-76 words per paragraph.
DIGEST_MIN_LIST_ENTRIES: Final[int] = 4
DIGEST_MAX_PARAGRAPH_WORDS: Final[float] = 45.0

@dataclass(frozen=True)
class Picture:
    """One picture the item states, and what a page needs before it can print it.

    `block` is the body index the picture sits at, or None when it is the item's own `image`
    that the body does not repeat. `plate` says the item itself offers this picture as its cover,
    so a page may crop it to the plate's role aspect.

    `aspect` is width over height, and `aspect_source` says where the number came from:
    `metadata` (the block states both dimensions), `filename-hint` (the numbers were parsed out
    of the asset's own name, which is a hint and never a measurement) or `unmeasured`. A picture
    the item carries is never suppressed for being unknown: it stands in `printable_pictures`
    with `aspect = None`.
    """

    block: int | None
    url: str
    aspect: float | None
    aspect_source: str
    caption: str | None
    plate: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "block": self.block,
            "url": self.url,
            "aspect": None if self.aspect is None else round(self.aspect, 4),
            "aspect_source": self.aspect_source,
            "caption": self.caption,
            "plate": self.plate,
        }


@dataclass(frozen=True)
class Figure:
    """A number the item states, kept with the clause that states it.

    `value` is the numeral as the source wrote it — not a derivation, not a percentage the
    engine computed. `clause` is the whole sentence it sits in, because a number without its
    context is a claim (`docs/adr/0071` §5). `salience` names how the clause gives it meaning.
    """

    value: str
    clause: str
    block: int
    start: int
    end: int
    clause_start: int
    clause_end: int
    salience: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "clause": self.clause,
            "block": self.block,
            "start": self.start,
            "end": self.end,
            "clause_start": self.clause_start,
            "clause_end": self.clause_end,
            "salience": self.salience,
        }


@dataclass(frozen=True)
class Shape:
    """How the item is built, and the numbers that decided it.

    A reader of the artifact has to be able to disagree with the verdict, so the evidence
    travels with it: `{"paragraphs": 45, "words_per_paragraph": 39.3, "headings": 0,
    "list_entries": 0}` is a claim a critic can check against the item.
    """

    kind: str
    evidence: Mapping[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "evidence": dict(self.evidence)}


@dataclass(frozen=True)
class MaterialProfile:
    """One item, measured: the facts every later decision reads, and the reason for each absence."""

    id: str
    title: str
    kind: str
    shape: Shape
    blocks: int
    words: int
    headings: tuple[int, ...]
    deck: str | None
    source_pictures: tuple[Picture, ...]
    printable_pictures: tuple[Picture, ...]
    refused_pictures: tuple[Reason, ...]
    prose: str
    quotation: Quotation | None
    figures: tuple[Figure, ...]
    refusal: Reason | None
    withheld: tuple[Reason, ...]

    def as_dict(self) -> dict[str, Any]:
        """The profile as the artifact a critic reads and a test can diff."""
        return {
            "id": self.id,
            "title": self.title,
            "kind": self.kind,
            "shape": self.shape.as_dict(),
            "blocks": self.blocks,
            "words": self.words,
            "headings": list(self.headings),
            "deck": self.deck,
            "source_pictures": [picture.as_dict() for picture in self.source_pictures],
            "printable_pictures": [picture.as_dict() for picture in self.printable_pictures],
            "refused_pictures": [reason.as_dict() for reason in self.refused_pictures],
            "prose": self.prose,
            "quotation": None if self.quotation is None else self.quotation.as_dict(),
            "figures": [figure.as_dict() for figure in self.figures],
            "refusal": None if self.refusal is None else self.refusal.as_dict(),
            "withheld": [reason.as_dict() for reason in self.withheld],
        }


def profile_item(item: Mapping[str, Any]) -> MaterialProfile:
    """Profile one item. Deterministic, no I/O, no model, nothing generated.

    The item's own refusal is decided first and returned before any candidate is extracted: an
    item with nothing to print must not be offered to a page with a quotation attached.
    """
    body = item_blocks(item)
    title = str(item.get("title") or "")
    kind = text_or_none(item.get("kind")) or "article"

    prose, cuts = _prose(body)
    headings = tuple(
        index
        for index, block in enumerate(body)
        if str(block.get("kind")) == "heading" and _carries_words(block)
    )
    entries = _list_entries(body)
    source_pictures, printable, refused_pictures = _pictures(item, title, body)
    words = len(item_text(None, item).split())
    shape = _shape(cuts, headings, entries)
    declared_deck = text_or_none(item.get("deck"))

    ident = str(item.get("id") or "")

    if not any(_carries_words(block) for block in body) and not printable:
        # No words and no picture, so nothing can print. The title and the deck are furniture
        # for text, and furniture alone is not a page.
        return MaterialProfile(
            id=ident,
            title=title,
            kind=kind,
            shape=shape,
            blocks=len(body),
            words=words,
            headings=headings,
            deck=None,
            source_pictures=source_pictures,
            printable_pictures=printable,
            refused_pictures=refused_pictures,
            prose=prose,
            quotation=None,
            figures=(),
            refusal=Reason(
                "item",
                "nothing-to-print",
                {"why": "no-text-no-picture", "blocks": len(body), "words": words},
            ),
            withheld=(),
        )

    deck, deck_reason = _deck(declared_deck, body)
    withheld: tuple[Reason, ...] = () if deck_reason is None else (deck_reason,)

    figures, figure_reason = _figures(prose, cuts)
    if figure_reason is not None:
        withheld = (*withheld, figure_reason)

    # A statistic and a pulled sentence from one paragraph would print the same words twice with
    # the number detached, so the quote is asked for with the figure's blocks out of bounds.
    quotation, quote_reason = quotation_of(
        prose, cuts, declared_deck or "", avoid=frozenset(figure.block for figure in figures)
    )
    if quote_reason is not None:
        withheld = (*withheld, quote_reason)

    return MaterialProfile(
        id=ident,
        title=title,
        kind=kind,
        shape=shape,
        blocks=len(body),
        words=words,
        headings=headings,
        deck=deck,
        refused_pictures=refused_pictures,
        source_pictures=source_pictures,
        printable_pictures=printable,
        prose=prose,
        quotation=quotation,
        figures=figures,
        refusal=None,
        withheld=withheld,
    )


def profile_material(material: Mapping[str, Any]) -> dict[str, MaterialProfile]:
    """Profile every item a material carries, keyed by item id: what a caller hands the contract.

    The contract receives profiles (`build_intent(..., profiles=...)`) and justifies the lead
    item's quotation, so this is the one line a composing caller needs — the stance pass, the
    slice's report and a second-shape rebuild all read the day through it.
    """
    items = material.get("items") or ()
    return {profile.id: profile for profile in (profile_item(item) for item in items)}


def _carries_words(block: Mapping[str, Any]) -> bool:
    """Does this block print a reader's words?

    The kind test is `segments.is_substantive` — a picture, a rule or a credit does not name a
    page — and the blankness test is added here, because a blank paragraph is of a substantive
    kind and still prints nothing.
    """
    if not is_substantive(block):
        return False
    text = block.get("text")
    if isinstance(text, str) and text.strip():
        return True
    entries = block.get("items")
    return isinstance(entries, list) and any(
        isinstance(entry, str) and entry.strip() for entry in entries
    )


def _list_entries(body: Sequence[Mapping[str, Any]]) -> int:
    """How many list entries the item prints: what makes a roundup a roundup."""
    return sum(
        len([entry for entry in block["items"] if isinstance(entry, str) and entry.strip()])
        for block in body
        if str(block.get("kind")) == "list" and isinstance(block.get("items"), list)
    )


def _prose(body: Sequence[Mapping[str, Any]]) -> tuple[str, tuple[Cut, ...]]:
    """The item's paragraphs, in body order, and where each one starts in the returned string.

    Every offset the profile records indexes this string, so a quotation or a figure is a slice
    of it, not a string that resembles a slice of it.
    """
    parts: list[str] = []
    cuts: list[Cut] = []
    offset = 0
    for index, block in enumerate(body):
        if not _carries_words(block) or str(block.get("kind")) not in PROSE_KINDS:
            continue
        text = str(block.get("text") or "")
        cuts.append(Cut(index, offset, text))
        parts.append(text)
        offset += len(text) + 1  # the newline the join adds
    return "\n".join(parts), tuple(cuts)


def _figures(prose: str, cuts: tuple[Cut, ...]) -> tuple[tuple[Figure, ...], Reason | None]:
    """Every number the item states that a page could set as a statistic, with its clause.

    A numeral alone is not a statistic. `contract._justify` and `contract._meaning` are the
    paper's one salience rule — a year on its own, a number inside an open parenthesis, and a
    sentence with no context noun are all withheld — and they are imported rather than copied
    so the profile and the page cannot disagree about which numbers count.
    """
    figures: list[Figure] = []
    numerals = 0
    refused: dict[str, int] = {}

    for cut in cuts:
        for begin, end in sentence_spans(cut.text):
            clause = cut.text[begin:end]
            for match in NUMBER.finditer(clause):
                token = match.group(0)
                numerals += 1
                if not has_substance(token.strip()):
                    refused["no-substance"] = refused.get("no-substance", 0) + 1
                    continue
                justified, why = justify(clause, match)
                salience = ""
                if justified:
                    _, salience = meaning(clause, match)
                    if salience == "no-meaning":
                        justified, why = False, "no-meaning"
                if not justified:
                    refused[why] = refused.get(why, 0) + 1
                    continue
                lead = len(token) - len(token.lstrip())
                trail = len(token) - len(token.rstrip())
                start = cut.offset + begin + match.start() + lead
                stop = cut.offset + begin + match.end() - trail
                figures.append(
                    Figure(
                        value=prose[start:stop],
                        clause=clause,
                        block=cut.block,
                        start=start,
                        end=stop,
                        clause_start=cut.offset + begin,
                        clause_end=cut.offset + end,
                        salience=salience,
                    )
                )

    if not figures:
        return (), Reason(
            "device",
            "no-stated-figure",
            {"numerals": numerals, "refused": dict(sorted(refused.items()))},
        )
    return tuple(figures), None


def _pictures(
    item: Mapping[str, Any], title: str, body: Sequence[Mapping[str, Any]]
) -> tuple[tuple[Picture, ...], tuple[Picture, ...], tuple[Reason, ...]]:
    """Every picture the item states, the ones a page may print, and why the rest may not.

    Three lists, because a ledger has to be able to say all three: the picture is in the source
    (`source_pictures`), the picture may print (`printable_pictures`), and this occurrence will
    not (`refused_pictures`). The two refusal codes are never one for the other:

    * `separator.divider` — the source's own words name it a rule (`dividers.divider_evidence`
      reads `alt`, `role` and the asset's name). A *shape* is not evidence of intent, so an
      unnamed 1600x100 strip is a picture and prints.
    * `picture.repeat` — this URL already has a printable occurrence earlier in the item.
      Not a divider, not a decoration: content that prints once.

    The item's own `image` is its cover: when the body repeats that URL the occurrence in the
    body is the cover, which is the same equality `measure.cover_plate` applies, so the picture
    is listed once.
    """
    cover = None
    image = item.get("image")
    if isinstance(image, Mapping):
        cover = text_or_none(image.get("url"))

    source: list[Picture] = []
    printable: list[Picture] = []
    refused: list[Reason] = []
    first_block: dict[str, int | None] = {}

    def take(block: int | None, url: str, origin: Mapping[str, Any], plate: bool) -> None:
        picture = _picture(block, url, origin, title, plate=plate)
        source.append(picture)
        evidence = divider_evidence(origin, identity_of(url), _size(origin))
        if evidence is not None:
            refused.append(
                Reason(
                    "picture",
                    "separator.divider",
                    {"block": block, "after_block": _after(block), "signal": evidence.signal},
                )
            )
            return
        if url in first_block:
            refused.append(
                Reason(
                    "picture",
                    "picture.repeat",
                    {
                        "block": block,
                        "after_block": _after(block),
                        "first_block": first_block[url],
                    },
                )
            )
            return
        first_block[url] = block
        printable.append(picture)

    if cover is not None:
        repeated = any(
            str(block.get("kind")) == "image" and text_or_none(block.get("url")) == cover
            for block in body
        )
        if not repeated:
            take(None, cover, image if isinstance(image, Mapping) else {}, plate=True)

    for index, block in enumerate(body):
        if str(block.get("kind")) != "image":
            continue
        url = text_or_none(block.get("url"))
        if url is None:
            refused.append(
                Reason("picture", "no-url", {"block": index, "after_block": _after(index)})
            )
            continue
        take(index, url, block, plate=url == cover)

    return tuple(source), tuple(printable), tuple(refused)


def _after(block: int | None) -> int | None:
    """The block a picture follows in source order: where a page resumes printing around it."""
    if block is None:
        return None
    return block - 1 if block else None


def _size(source: Mapping[str, Any]) -> tuple[int, int] | None:
    """The source size in pixels, or None when nothing readable states a usable one.

    A size parsed from a filename can state a zero (`123x00.png`), which is not a dimension but
    a broken name: it is treated as unknown, so nothing divides by it and the picture stays.
    """
    size = image_size(source)
    if size is None or size[0] <= 0 or size[1] <= 0:
        return None
    return size


def _aspect(source: Mapping[str, Any]) -> tuple[float | None, str]:
    """The picture's aspect, and where the number came from.

    `metadata` when the block states both dimensions; `filename-hint` when they were parsed out
    of the asset's own name — a hint, never a measurement; `unmeasured` when neither states a
    usable number. A number from a filename may not be described as measured.
    """
    width = source.get("width")
    height = source.get("height")
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        return width / height, "metadata"
    size = _size(source)
    if size is not None:
        return size[0] / size[1], "filename-hint"
    return None, "unmeasured"


def _picture(
    block: int | None, url: str, source: Mapping[str, Any], title: str, *, plate: bool
) -> Picture:
    """One picture, with the aspect read from the item or said to be unmeasured."""
    aspect, aspect_source = _aspect(source)
    return Picture(
        block=block,
        url=url,
        aspect=aspect,
        aspect_source=aspect_source,
        caption=_caption(source.get("alt"), title),
        plate=plate,
    )


def _caption(alt: object, title: str) -> str | None:
    """The source's own words for a picture, when they are a caption and not its headline.

    A publisher that repeats the headline in `alt` is labelling the picture for a screen
    reader; printing that as a caption prints the headline twice. In the frozen corpus 34 of 65
    pictures do exactly that, 30 carry no `alt` at all, and one states a caption — so a page
    that prints captions prints almost none, which is the material's fact and not a choice.
    """
    words = squash(alt)
    if not words or words == squash(title):
        return None
    return str(alt).strip()


def _deck(
    declared: str | None, body: Sequence[Mapping[str, Any]]
) -> tuple[str | None, Reason | None]:
    """The item's deck, or the reason a page may not print one.

    A deck the body already prints word for word is a credit line or a promo run, not a
    subtitle: `contract.prints_the_deck` is the paper's one test for it, so the same words
    cannot print twice under one headline.
    """
    if declared is None:
        return None, None
    for index, block in enumerate(body):
        if prints_the_deck(declared, block.get("kind"), block.get("text")):
            return None, Reason("deck", "repeated-in-note", {"block": index})
    return declared, None


def _shape(cuts: tuple[Cut, ...], headings: tuple[int, ...], entries: int) -> Shape:
    """Single subject, digest or directory, with the numbers that decided it.

    Two tests and three shapes, and the thresholds measured from the corpus rather than chosen
    from taste — see `DIRECTORY_MIN_HEADINGS` and `DIGEST_MIN_LIST_ENTRIES`. A shape is a claim
    about how the item is built, so the profile states the evidence beside it.
    """
    paragraphs = len(cuts)
    words = sum(len(cut.text.split()) for cut in cuts)
    per_paragraph = words / paragraphs if paragraphs else 0.0
    evidence: dict[str, Any] = {
        "paragraphs": paragraphs,
        "words_per_paragraph": round(per_paragraph, 1),
        "headings": len(headings),
        "list_entries": entries,
    }
    if len(headings) >= DIRECTORY_MIN_HEADINGS and per_paragraph < DIRECTORY_MAX_PARAGRAPH_WORDS:
        return Shape(DIRECTORY, evidence)
    if entries >= DIGEST_MIN_LIST_ENTRIES and per_paragraph < DIGEST_MAX_PARAGRAPH_WORDS:
        return Shape(DIGEST, evidence)
    return Shape(SINGLE, evidence)


def _asset(url: str) -> str:
    """The asset's own name, for a record that names a picture without quoting its address.

    The last path segment is what a publisher names its pictures with (`Screenshot-…png`,
    `floating_linebreak_600px-1.png`), and it is the whole of the identity a reader can check.
    A data URI has no name, so it says so rather than printing a fragment of its own markup.
    """
    if url.startswith("data:"):
        return "data-uri"
    return url.rsplit("/", 1)[-1][:80]
