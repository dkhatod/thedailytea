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
  the body repeats it (DK0368 report, fact 5). The deck, brief and summary rules
  live in `facts.body_summary`; page furniture inside text is `facts.body_chrome`.

- **feed chrome** — a paragraph that is only a link label ("Comments", "Read full
  article") is the feed's navigation, not the publisher's sentence, and it is
  removed with its label recorded (`facts.clean`, `contracts.facts.BodyEdit`).
- **a publisher's promotion** — a description's call to action, a plug, or a line
  of bare links is the publisher asking the reader to go elsewhere; it does not
  print (`facts.clean.promotion_kind`).
- **a repeated picture** — a body picture that is the item's own picture resized
  is the same photograph twice on two pages, so the body copy goes and the record
  says so (`facts.pictures.same_photograph`).
- **a block that is not language** — a long paragraph whose characters are mostly
  not letters is bytes an extractor typed as prose, and it is refused whole with
  `source_chrome`; `facts.body_chrome.not_text` states the reason.
- **the page's own panels** — a byline widget, a speaker-bio panel and a week's
  rundown printed one line per paragraph are the source's frame, not its article
  (`facts.body_chrome`, TASK-DK0463). The rundown loses no word: it is joined into
  the list it already is.

An unknown block kind or a block that cannot satisfy the contract raises
`FactsError`: a closed set that drifted must not lose a block's words quietly.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import urlsplit

from app.curated.contracts.facts import BlockKind, BodyBlock, BodyEditKind, Picture, TextExtent

from .body_chrome import (
    SENTENCE_END,
    UI_WORDS,
    backref_mark,
    byline_close_line,
    credit_line,
    credit_panel,
    crumb_line,
    doubled_author_line,
    label_words,
    named_logo_line,
    navigation_line,
    not_text,
    page_chrome,
    person_panel,
    polluted,
    rundown_line,
)
from .clean import chrome_kind, promotion_kind, prose
from .pictures import (
    is_beacon,
    is_divider_band,
    is_furniture_alt,
    is_source_chrome_picture,
    photo_key,
    same_photograph,
    sized,
)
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


# --- the page's own furniture, on a body that still carries it -------------------
#
# 35 of 68 stories could not be fetched again, so their stored blocks are the whole page:
# the site's section bar, its text-size settings, its sign-in and comment loaders, its
# rights footer and a caption the page printed twice (live 2026-11-16, the FT lead printed
# whole). Two mechanisms drop them and neither needs a re-fetch, because both read the
# blocks that are stored:
#
# - **a stock phrase** the site prints in a control, matched anywhere in the paragraph;
# - **a label run**, a short paragraph whose every word belongs to the vocabulary of page
#   furniture ("Forum Subscribe Story text Size Small Standard Large"). It has to be short
#   and it must not end a sentence: prose ends, a menu does not.
#
# A rights line is the third shape (a `©`, or "all rights reserved").


#: What a site's blurb says about itself: a span of years, which a name at the head of a
#: question never carries.
_AGE_OF_SITE = re.compile(
    r"\b(?:for|since|over)\s+(?:\d+|over\s+\d+|a|two|three)\s+(?:years?|decades?)\b",
    re.IGNORECASE,
)

#: The longest paragraph that can be a list item the page split off: a label, not a sentence.
JOINED_ITEM_WORDS = 4


#: The longest a site's own blurb can be: a footer's paragraph, not a feature.
ABOUT_SITE_WORDS = 70


#: A rail item's rank, as a site numbers its most-read list: "1. ", "2) ".
_RAIL_ITEM = re.compile(r"^\d{1,2}\s*[.)]\s+\S")

#: A menu is a list of short section names, and a majority of them name sections.
NAV_MIN_ITEMS = 4
NAV_ITEM_WORDS = 3
NAV_SECTION_NAMES = (
    "ai",
    "biz it",
    "biz and it",
    "cars",
    "culture",
    "gaming",
    "health",
    "policy",
    "science",
    "security",
    "space",
    "tech",
    "reviews",
    "feature",
    "entertainment",
    "business",
    "sports",
    "world",
    "opinion",
    "politics",
    "technology",
    "gadgets",
    "apps",
    "video",
    "videos",
    "podcasts",
    "news",
    "home",
    "about us",
    "staff directory",
    "newsletters",
    "general faq",
    "posting guidelines",
    "ai policy",
    "rss feeds",
    "facebook",
    "threads",
    "instagram",
    "youtube",
    "rss",
    "hyperlight",
    "day and night",
    "dark",
    "system",
    "notifications",
)
NAV_SECTIONS = frozenset(NAV_SECTION_NAMES)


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


def _picture_marks(raw: list[Any]) -> tuple[Counter[str], set[str]]:
    """The body's pictures counted, and the keys that repeat as the author's marks.

    A key is a mark only when one copy has body content between it and another copy:
    two sizes of one photograph printed one after the other are one picture, not a
    section break. Any non-picture block separates; a different picture does not.
    """
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    content_since: set[str] = set()
    marks: set[str] = set()
    for entry in raw:
        url = entry.get("url") if isinstance(entry, dict) and entry.get("kind") == "image" else None
        if not isinstance(url, str):
            content_since |= seen
            continue
        key = photo_key(url)
        counts[key] += 1
        if counts[key] > 1 and key in content_since:
            marks.add(key)
        content_since.discard(key)
        seen.add(key)
    return counts, marks


def cleaned(raw: object, *, lead: str | None = None) -> Body:
    """The payload's body as contract blocks, without what the publisher wrapped in it.

    `lead` is the item's own picture address, so a body picture that is that picture
    resized is dropped as a repeat.
    """
    if not isinstance(raw, list):
        return Body(blocks=[])
    blocks_out: list[BodyBlock] = []
    kept_at: list[int] = []
    modules_at: list[int] = []
    edits: list[tuple[BodyEditKind, str]] = []
    lists_seen: list[tuple[str, ...]] = []
    # Every copy of a picture repeated with content between the copies goes: the first
    # one is not a lead the writer chose, but one of the marks the writer used to
    # separate sections. Copies printed one after the other are one picture duplicated
    # at another size, so the first stays and the rest go as `duplicate_picture`.
    counts, author_marks = _picture_marks(raw)
    duplicates = {key for key, count in counts.items() if count > 1} - author_marks
    kept_duplicates: set[str] = set()
    withholds = False
    for position, entry in enumerate(raw):
        block = _one_block(entry)
        if block is None:
            continue
        if block.kind == "image":
            address = block.picture.url if block.picture is not None else None
            if lead and address and same_photograph(address, lead):
                if photo_key(address) in author_marks:
                    # The writer repeated this picture inside the body with content
                    # between the copies: every copy is a mark, and the lead it repeats
                    # is no lead either.
                    edits.append(("author_divider", address))
                    blocks_out.append(
                        BodyBlock(
                            kind="divider",
                            words=0,
                            divider_copies=counts.get(photo_key(address), 1),
                        )
                    )
                    kept_at.append(position)
                else:
                    # One hero repeated at the top of the body is a layout duplicate,
                    # not the author's section break: keep the lead, drop this copy.
                    edits.append(("duplicate_picture", address))
                continue
            if is_furniture_alt(_alt(entry)):
                edits.append(("beacon", address or ""))
                continue
            if is_source_chrome_picture(block.picture, alt=_alt(entry)):
                edits.append(("source_chrome", address or ""))
                continue
            if is_divider_band(block.picture):
                # A long strip under a heading is the author's own rule: the paper
                # prints a break, never a band stretched across a column (DK0402).
                edits.append(("author_divider", address or ""))
                blocks_out.append(BodyBlock(kind="divider", words=0, divider_copies=1))
                kept_at.append(position)
                continue
            if block.picture is not None and is_beacon(
                block.picture.url, width=block.picture.px_w, height=block.picture.px_h
            ):
                edits.append(("beacon", address or ""))
                continue
            if address and photo_key(address) in author_marks:
                edits.append(("author_divider", address))
                blocks_out.append(
                    BodyBlock(
                        kind="divider", words=0, divider_copies=counts.get(photo_key(address), 1)
                    )
                )
                kept_at.append(position)
                continue
            if address:
                key = photo_key(address)
                if key in duplicates:
                    if key in kept_duplicates:
                        edits.append(("duplicate_picture", address))
                        continue
                    kept_duplicates.add(key)
            blocks_out.append(block)
            kept_at.append(position)
            continue
        if block.kind == "list":
            items: list[str] = []
            marks: list[str] = []
            for item in block.items:
                mark = backref_mark(item)
                if mark:
                    marks.append(mark)
                    items.append(item[: -len(mark)].rstrip())
                else:
                    items.append(item)
            if marks:
                edits.extend(("chrome", mark) for mark in marks)
                block = block.model_copy(
                    update={"items": items, "words": block_words("list", None, items)}
                )
        kind = _removal(block)
        if kind is None and block.kind == "list":
            kind = _list_removal(block, lists_seen)
        if kind is None:
            blocks_out.append(block)
            kept_at.append(position)
            continue
        edits.append((kind, block.text or " ".join(block.items)))
        modules_at.append(position)
        withholds = withholds or (kind == "chrome" and chrome_kind(block.text) == "continue")
    blocks_out, panel_edits = _without_panels(blocks_out, kept_at=kept_at, modules_at=modules_at)
    edits.extend(panel_edits)
    return Body(
        blocks=_collapsed_dividers(_joined_list(blocks_out)),
        edits=tuple(edits),
        withholds=withholds,
    )


def _collapsed_dividers(blocks: list[BodyBlock]) -> list[BodyBlock]:
    """One author break per run, and none where a body starts or ends.

    A break at the first or last block separates nothing: it is ornament at a column
    edge, not a section the author made. Consecutive pictures become one break.
    """
    kept: list[BodyBlock] = []
    for block in blocks:
        if block.kind != "divider":
            kept.append(block)
            continue
        if not kept:
            continue
        if kept[-1].kind == "divider":
            previous = kept[-1]
            kept[-1] = previous.model_copy(
                update={
                    "divider_copies": (previous.divider_copies or 1) + (block.divider_copies or 1)
                }
            )
        else:
            kept.append(block)
    while kept and kept[-1].kind == "divider":
        kept.pop()
    return kept


def without_furniture(
    blocks: list[BodyBlock],
    *,
    title: str,
    url: str | None,
    names: tuple[str, ...] = (),
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """The blocks without the two the page's own frame needs the item to judge.

    Both rules need a fact that the body alone does not carry:

    - **the title again.** A fetched page prints the headline as its `<h1>` and again in a
      section heading; a column that prints the heading under the title is reading the page,
      not the article (live 2026-11-16: the Ars lead opened with its own title as a heading).
      Only a heading counts: a paragraph that repeats the title is the writer opening with
      it, which is the article.
    - **the site talking about itself.** A blurb that opens with the site's own domain
      label ("Ars Technica has been separating the signal from the noise for over 25
      years") is the footer's, whatever the site is called: the label comes from the
      item's own address, so no site is named in this module.
    - **a masthead printed as prose.** A welded brand plus `logo.` goes only when the
      brand is corroborated by a name the source states or by its domain label; the
      same words from an unknown source are the writer's and stay (`names`).
    """
    host = _domain_label(url)
    domain_label = host
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    headline = comparable_words(title)
    for block in blocks:
        text = block.text or " ".join(block.items)
        if headline and block.kind == "heading" and comparable_words(text) == headline:
            edits.append(("chrome", text))
            continue
        if host and block.kind == "paragraph" and _about_the_site(text, host):
            edits.append(("chrome", text))
            continue
        if named_logo_line(text, names=(*names, domain_label)):
            edits.append(("chrome", text))
            continue
        kept.append(block)
    return kept, edits


def alts_of(raw: object) -> Callable[[str], str | None]:
    """A lookup from a picture's address to the alt the source wrote beside it.

    The block set keeps an alt nowhere (`facts.body._one_block` maps a picture to a
    `Picture`, and a `Picture.label` is the placeholder's words), so the promotion reads the
    alt from the raw payload entry that carried it.
    """
    by_address: dict[str, str | None] = {}
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict) and entry.get("kind") == "image":
                url = entry.get("url")
                if isinstance(url, str):
                    by_address[url] = _alt(entry)

    def lookup(url: str) -> str | None:
        return by_address.get(url)

    return lookup


def _domain_label(url: str | None) -> str:
    """The site's own name as one folded word: `arstechnica` from its address."""
    if not isinstance(url, str) or "//" not in url:
        return ""
    host = urlsplit(url).netloc.casefold().removeprefix("www.")
    label = host.split(".")[0]
    return "".join(char for char in label if char.isalnum())


def _about_the_site(text: str, label: str) -> bool:
    """Whether a paragraph opens with the site's own name and describes it, with a history.

    Two facts together, because the name alone is not one: an interview prints the site's
    name at the head of every question ("Blackbird Spyplane: I've had the new album…"), and
    fifteen real paragraphs went with the blurb before the duration was required (measured
    on live 2026-11-16, DK0402). A blurb says how long the site has been doing this.
    """
    if not label or len(text.split()) > ABOUT_SITE_WORDS:
        return False
    opening = "".join(char.casefold() for char in " ".join(text.split()[:3]) if char.isalnum())
    if not opening.startswith(label):
        return False
    return _AGE_OF_SITE.search(text) is not None


#: A list item's marker, as a page writes one when the list was split into paragraphs.
_LIST_MARKER = re.compile(r"^\s*(?:[-*\u2022\u00b7]|\(?\d{1,2}[.)])\s+")


def _joined_list(blocks: list[BodyBlock]) -> list[BodyBlock]:
    """A run of list items the page split into paragraphs, back as one list.

    A fetched page that loses its `<ul>` prints each item as its own paragraph ("1", "2",
    "18", "#hermitcraft #etho #minecraft"), and a column of one-word paragraphs is not the
    article: it is a list the block set can print properly (`residue.txt`, DK0402). Two or
    more consecutive marked or very short paragraphs become one list block; the words are
    kept, their order is kept, and the marker is dropped because the list states it.
    """
    out: list[BodyBlock] = []
    run: list[str] = []
    for block in [*blocks, None]:
        item = _list_item(block) if block is not None else None
        if item is not None:
            run.append(item)
            continue
        if len(run) >= 2:
            out.append(
                BodyBlock(
                    kind="list",
                    items=run,
                    words=sum(block_words("paragraph", text, []) for text in run),
                )
            )
        elif run:
            words = block_words("paragraph", run[0], [])
            out.append(BodyBlock(kind="paragraph", text=run[0], words=words))
        run = []
        if block is not None:
            out.append(block)
    return out


def _list_item(block: BodyBlock) -> str | None:
    """The item a paragraph carries, when that paragraph is a list item on its own."""
    if block.kind != "paragraph" or not block.text.strip():
        return None
    marked = _LIST_MARKER.match(block.text)
    if marked is not None:
        return block.text[marked.end() :].strip() or None
    if rundown_line(block.text):
        # A week's rundown prints one item per line. Its rows are the publisher's own words,
        # so nothing is removed: two or more rows become the list they are, and a cut never
        # falls between them (`facts.breaks` never breaks after a list).
        return block.text.strip()
    words = block.text.split()
    if len(words) <= JOINED_ITEM_WORDS and not block.text.rstrip().endswith(SENTENCE_END):
        return block.text.strip()
    return None


def _removal(block: BodyBlock) -> BodyEditKind | None:
    """Why this paragraph does not print, or `None` when it is the publisher's prose."""
    if block.kind != "paragraph":
        return None
    if not_text(block.text):
        return "source_chrome"
    if chrome_kind(block.text) is not None:
        return "chrome"
    if (
        page_chrome(block.text)
        or polluted(block.text)
        or crumb_line(block.text)
        or doubled_author_line(block.text)
        or byline_close_line(block.text)
        or navigation_line(block.text)
    ):
        return "chrome"
    return promotion_kind(block.text)


def _without_panels(
    blocks: list[BodyBlock],
    *,
    kept_at: list[int],
    modules_at: list[int],
) -> tuple[list[BodyBlock], list[tuple[BodyEditKind, str]]]:
    """The blocks without the page's module about a person, and one edit per line printed.

    Two shapes are that module, and both need a *run*: a speaker panel's `Name - role`
    lines, and the author box the page split into a name line and a line that opens
    mid-sentence ("is a news writer focused on …"). One such line alone can be the writer
    attributing a quotation or signing a letter, so one block cannot prove it.

    The author box needs a second fact as well, because a real sentence that opens with a
    name can look the same from two blocks: the pair has to stand inside the page's own
    module (a chrome removal within the three blocks before it, `modules_at`) or at the
    body's tail, which is where a page prints an author. A name and a bio alone in the
    middle of the article stay (owner's ruling, 2026-11-23).
    """
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    index = 0
    while index < len(blocks):
        start = index
        while (
            index < len(blocks)
            and _paragraph_text(blocks[index])
            and credit_line(blocks[index].text or "")
        ):
            index += 1
        if credit_panel([blocks[position].text or "" for position in range(start, index)]):
            edits.extend(
                ("chrome", blocks[position].text or "") for position in range(start, index)
            )
            continue
        index = start
        pair = (
            index + 1 < len(blocks)
            and _paragraph_text(blocks[index])
            and _paragraph_text(blocks[index + 1])
            and person_panel(blocks[index].text or "", blocks[index + 1].text or "")
            and _inside_a_module(kept_at[index], modules_at, blocks, index)
        )
        if pair:
            edits.extend(("chrome", blocks[position].text or "") for position in (index, index + 1))
            index += 2
            continue
        kept.append(blocks[index])
        index += 1
    return kept, edits


#: How close the page's own module has to stand to a name-and-bio pair for the pair to be
#: part of it. Three blocks is the widest gap a page leaves between its dateline, its
#: byline widget and its author box (measured on the open corpus).
MODULE_REACH = 3


def _inside_a_module(
    position: int, modules_at: list[int], blocks: list[BodyBlock], index: int
) -> bool:
    """Whether a name-and-bio pair stands in the page's author module, or at the tail."""
    if any(0 <= position - removed <= MODULE_REACH for removed in modules_at):
        return True
    return index + 1 >= len(blocks) - 1


def _paragraph_text(block: BodyBlock) -> bool:
    """Whether a block is a paragraph with words, the only shape a panel line takes."""
    return block.kind == "paragraph" and bool((block.text or "").strip())


def _list_removal(block: BodyBlock, seen: list[tuple[str, ...]]) -> BodyEditKind | None:
    """Why a list is the site's menu rather than the article's list, or `None`.

    `seen` is every list before this one in the same body, which the menus of a fetched
    page repeat (a section bar printed twice, a footer once).
    """
    items = tuple(_flatten(item) for item in block.items if item.strip())
    if not items:
        return None
    numbered = any(any(char.isdigit() for char in item) for item in items)
    repeated = (
        len(items) >= NAV_MIN_ITEMS and not numbered and any(items == other for other in seen)
    )
    seen.append(items)
    if repeated:
        return "chrome"
    if len(items) >= 2 and all(item in NAV_SECTIONS for item in items):
        return "chrome"
    if _label_list(block.items):
        return "chrome"
    if site_menu(block.items):
        return "chrome"
    if _numbered_rail(block.items):
        return "chrome"
    if len(items) < NAV_MIN_ITEMS or any(len(item.split()) > NAV_ITEM_WORDS for item in items):
        return None
    sections = sum(1 for item in items if item in NAV_SECTIONS)
    return "chrome" if sections * 3 >= len(items) * 2 else None


def _label_list(items: list[str]) -> bool:
    """Whether every item is a control's label: "Contact us / Advertise with us / Reprints".

    Two items are enough: a menu of two links is still a menu, and no article writes a list
    of nothing but the words a page puts in its own buttons.
    """
    if len(items) < 2 or len(items) > 12:
        return False
    for item in items:
        words = [word for word in label_words(item) if word and not word.isdigit()]
        if not words or len(words) > 4 or not all(word in UI_WORDS for word in words):
            return False
    return True


def site_menu(items: Sequence[str]) -> bool:
    """Whether a list is the page's own menu, though one item is not a control.

    A page prints its own name in its own menu: the live day stored
    `Blog / About / Search / Techdirt` and printed all four under a story on page 16
    (DK0411). Three of them are labels and the fourth is the site — so a menu is not
    *only* labels (`_label_list`); it is **at least half** the page's own words, with
    every item a short label that ends no sentence (a menu prints no prose).

    Measured over the whole corpus (1,321 list blocks, six days): the rule refuses 7
    lists, all of them an hnrss site menu, and keeps every article's own list — the
    "places" and "contents" lists below, and The Ankler's three long named lines.
    """
    if len(items) < 2 or len(items) > 12:
        return False
    labels = 0
    for item in items:
        flat = " ".join(str(item).split())
        if not flat or len(flat.split()) > NAV_ITEM_WORDS or flat.endswith(SENTENCE_END):
            return False
        words = [word for word in label_words(flat) if word and not word.isdigit()]
        if words and all(word in UI_WORDS for word in words):
            labels += 1
    return labels >= 2 and labels * 2 >= len(items)


def _numbered_rail(items: list[str]) -> bool:
    """Whether a list is a site's ranked rail: "1. Vulcan rocket fails…" to five.

    The shape is general: every item opens with a rank, and no item ends a sentence, which
    is how a rail of headlines reads and how a recipe's numbered steps do not.
    """
    if len(items) < NAV_MIN_ITEMS:
        return False
    for item in items:
        match = _RAIL_ITEM.match(" ".join(item.split()))
        if match is None or str(item).rstrip().endswith((".", "!", "?")):
            return False
    return True


def _flatten(text: str) -> str:
    """A menu label as one comparable string: folded, `&` spelled, punctuation gone."""
    folded = text.casefold().replace("&", " and ")
    return " ".join("".join(char if char.isalnum() else " " for char in folded).split())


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


def comparable_words(text: str) -> str:
    """A text reduced to comparable words: folded, without punctuation or spacing noise."""
    letters = "".join(char if char.isalnum() else " " for char in text.casefold())
    return " ".join(letters.split())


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
        sharpness=entry.get("sharpness"),
        contrast=entry.get("contrast"),
        focus_x=entry.get("focus_x"),
        focus_y=entry.get("focus_y"),
        ink=entry.get("ink"),
        flat=entry.get("flat"),
        edge=entry.get("edge"),
        missing=entry.get("missing"),
    )


def _alt(entry: object) -> str | None:
    """A picture block's own alt text, which is where an author portrait says what it is."""
    if not isinstance(entry, dict):
        return None
    value = entry.get("alt")
    return value if isinstance(value, str) else None
