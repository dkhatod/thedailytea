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
  says so (`facts.pictures.same_photograph`).

An unknown block kind or a block that cannot satisfy the contract raises
`FactsError`: a closed set that drifted must not lose a block's words quietly.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, cast
from urllib.parse import urlsplit

from app.curated.contracts.facts import BlockKind, BodyBlock, BodyEditKind, Picture, TextExtent

from .clean import chrome_kind, promotion_kind, prose
from .pictures import is_beacon, is_furniture_alt, same_photograph, sized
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

#: Stock phrases a page prints in its own chrome. Matched case-insensitively, anywhere in
#: the paragraph: a sentence that quotes one of these is furniture with words around it.
UI_PHRASES: tuple[str, ...] = (
    "skip to content",
    "skip to main content",
    "the homepage",
    "this is the title for the native ad",
    "will be added to your daily email digest",
    "advertiser content from",
    "sign in to see your notifications",
    "manage preferences",
    "minimize to nav",
    "text settings",
    "loading comments",
)

#: The words a page writes in its controls and never in its article (measured over every
#: private day: each one appears in chrome, and a paragraph made only of them is chrome).
_UI_VOCABULARY = """
sign in out log login logout subscribe subscriber subscribers subscription subscriptions
follow notifications notification search share print customize preferences settings text
story size small standard large wide links orange only theme dark light system day night
pin learn more to width minimize nav navigation drawer hamburger menu button close logo forum
comments comment loading prev previous next most read popular contact about us staff directory
newsletters newsletter faq posting guidelines policy rss feeds feed blog blogs archive archives
dashboard edit post profile
account howdy connecting changelog customize advertise reprints with and for of terms privacy
"""
UI_WORDS = frozenset(_UI_VOCABULARY.split())

#: The longest a label run can be: a control bar, not a paragraph.
UI_LINE_WORDS = 24

#: What a site's blurb says about itself: a span of years, which a name at the head of a
#: question never carries.
_AGE_OF_SITE = re.compile(
    r"\b(?:for|since|over)\s+(?:\d+|over\s+\d+|a|two|three)\s+(?:years?|decades?)\b",
    re.IGNORECASE,
)

#: The longest paragraph that can be a list item the page split off: a label, not a sentence.
JOINED_ITEM_WORDS = 4

#: The words a rail or a module prints as its own title: furniture, never a sentence.
_RAIL_WORDS = frozenset(
    [
        "contributing",
        "customise",
        "customize",
        "most",
        "popular",
        "notifications",
        "related",
        "trending",
        "featured",
        "latest",
        "editors",
        "picks",
        "recommended",
        "more",
        "from",
        "contact",
        "about",
        "us",
    ]
)

#: The longest a rail's title can be: "More from Ars" is three words, not a sentence.
RAIL_TITLE_MAX_WORDS = 6

#: The longest a site's own blurb can be: a footer's paragraph, not a feature.
ABOUT_SITE_WORDS = 70

#: What a sentence ends with; a label run never has one (a menu is not a sentence).
_SENTENCE_END = (".", "!", "?", "\u2026", ":")

#: The marks a rights footer carries. A `\u00a9` alone is a rights line only in a short
#: paragraph: a binary block decodes stray bytes to `\u00a9` and is not a footer, so the
#: phrase "all rights reserved" is what convicts a long paragraph.
RIGHTS_PHRASES: tuple[str, ...] = ("all rights reserved", "all rights are reserved")
RIGHTS_SIGN = "\u00a9"
RIGHTS_MAX_WORDS = 60

#: A duplicated sentence belongs to a caption the page printed twice, never to prose.
REPEAT_MIN_WORDS = 8
REPEAT_MAX_WORDS = 90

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


def page_chrome(text: str) -> bool:
    """Whether a paragraph is the page's own furniture rather than the publisher's prose.

    A caption the page printed twice is furniture too: the same sentence twice is a
    duplicate the reader has already read beside the picture.
    """
    flat = " ".join(text.split())
    if not flat:
        return True
    low = flat.casefold()
    if low.startswith(SITE_OPENERS):
        return True
    if any(phrase in low for phrase in UI_PHRASES):
        return True
    if any(phrase in low for phrase in RIGHTS_PHRASES):
        return True
    if RIGHTS_SIGN in low and len(flat.split()) <= RIGHTS_MAX_WORDS:
        return True
    if _label_run(flat) or _byline(flat) or _repeated_phrase(flat) or _polluted(flat):
        return True
    if _rail_title(flat):
        return True
    return _repeated_sentence(flat)


def _rail_title(text: str) -> bool:
    """Whether a paragraph is a rail's or a module's title rather than a sentence.

    Measured on live 2026-11-16 (`residue.txt`): the lines a page still printed as prose were
    "Contributing", "Most Popular", "Notifications DrawerThe VergeThe Verge logo." — a short
    line, every word capitalised or welded to the next, and no sentence in it. A real one-line
    paragraph ends a sentence ("So I cleared it.") and is never all initials.
    """
    words = text.split()
    if not words or len(words) > RAIL_TITLE_MAX_WORDS:
        return False
    if text.rstrip().endswith(_SENTENCE_END):
        return False
    capitalised = sum(1 for word in words if word[:1].isupper())
    if capitalised * 10 < len(words) * 8:
        return False
    # A name in title case is not a rail: "Khalil Gibran" is a line of the article. What
    # convicts is a weld (two labels printed without a space) or a word the page uses in its
    # own menus — the shapes `residue.txt` measured.
    if any(_welded(word) for word in words):
        return True
    return all(word.casefold().strip(".,:;!?") in _RAIL_WORDS for word in words)


def _welded(word: str) -> bool:
    """Whether two labels were printed as one token: "VergeThe", "DrawerThe", "4-Max"."""
    for left, right in itertools.pairwise(word):
        if not (left.islower() or left.isdigit()):
            continue
        if right.isupper():
            return True
    return False


#: A date and a clock time, as a page prints beside a writer's name: "Nov 13, 2026 4:59 pm".
_BYLINE_DATE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},\s+\d{4}"
    r"\s+\d{1,2}:\d{2}\s*(?:am|pm)\b",
    re.IGNORECASE,
)

#: The longest a byline line can be: a name, a date, and a count of comments.
BYLINE_MAX_WORDS = 25

#: How many words in a row a page may print twice before it is a template, not prose.
REPEAT_PHRASE_WORDS = 5

#: A promotion of the site's own other work, which opens a line: "More from Ars".
SITE_OPENERS: tuple[str, ...] = ("more from ", "see all by ", "read more from ")


def _byline(text: str) -> bool:
    """Whether a short paragraph is a writer's name, a date and a comment count.

    "Name - Nov 13, 2026 4:59 pm | 100 ... ... ..." is the page's stamp; a date and a
    clock time inside a line that has no sentence in it are a stamp, not the article.
    """
    if len(text.split()) > BYLINE_MAX_WORDS or _BYLINE_DATE.search(text) is None:
        return False
    return not text.rstrip().endswith((".", "\u2026")) or text.count("...") > 0


def _repeated_phrase(text: str) -> bool:
    """Whether the same run of words stands twice in a row: a template, not a sentence.

    A page glues its author module to itself ("Beth Mole Senior Health Reporter Beth Mole
    Senior Health Reporter …"), and no writer writes five words twice in a row.
    """
    words = text.split()
    if len(words) > REPEAT_MAX_WORDS:
        return False  # a long paragraph is prose; a template module is short
    run = REPEAT_PHRASE_WORDS
    for start in range(len(words) - 2 * run + 1):
        left = [word.casefold().strip(".,;:!?\u2013\u2014-") for word in words[start : start + run]]
        right = [
            word.casefold().strip(".,;:!?\u2013\u2014-")
            for word in words[start + run : start + 2 * run]
        ]
        if left == right:
            return True
    return False


def _label_run(text: str) -> bool:
    """Whether every word of a short paragraph belongs to the vocabulary of controls."""
    words = len(text.split())
    if words > UI_LINE_WORDS or text.endswith(_SENTENCE_END):
        return False
    labels = [word for word in _label_words(text) if word]
    # A count is furniture beside a label ("100 Comments Comments Forum view"): a bare
    # number explains nothing on its own, so it neither convicts nor absolves the line.
    labels = [word for word in labels if not word.isdigit()]
    return bool(labels) and all(word in UI_WORDS for word in labels)


def _label_words(text: str) -> list[str]:
    """A control bar's words: split at spaces, punctuation and the camel joins a page uses."""
    words: list[str] = []
    for token in text.split():
        current = ""
        for index, char in enumerate(token):
            if not char.isalnum():
                words.append(current.casefold())
                current = ""
                continue
            if char.isupper() and index and token[index - 1].islower():
                words.append(current.casefold())
                current = ""
            current += char
        words.append(current.casefold())
    return words


def _repeated_sentence(text: str) -> bool:
    """Whether the same sentence stands twice in one paragraph, as a caption does.

    A page prints a picture's caption in the figure and again in the body's first
    paragraph (the FT lead's 66-word block is one caption twice). Prose that repeats
    itself for effect is not this: the repetition has to be a whole sentence and the
    paragraph has to be short enough to be a caption block.
    """
    words = text.split()
    if len(words) > REPEAT_MAX_WORDS:
        return False
    sentences = _sentences(text)
    seen: set[tuple[str, ...]] = set()
    for sentence in sentences:
        key = tuple(word.casefold() for word in sentence)
        if len(key) >= REPEAT_MIN_WORDS and key in seen:
            return True
        seen.add(key)
    return False


def _sentences(text: str) -> list[list[str]]:
    """A paragraph's sentences, as lists of words (a full stop and a space split them)."""
    out: list[list[str]] = []
    current: list[str] = []
    for word in text.split():
        current.append(word)
        if word.endswith((".", "!", "?")):
            out.append(current)
            current = []
    if current:
        out.append(current)
    return out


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
    blocks_out: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    lists_seen: list[tuple[str, ...]] = []
    pictures: list[str] = []
    withholds = False
    for entry in raw:
        block = _one_block(entry)
        if block is None:
            continue
        if block.kind == "image":
            address = block.picture.url if block.picture is not None else None
            if lead and address and same_photograph(address, lead):
                edits.append(("duplicate_picture", address))
                continue
            if is_furniture_alt(_alt(entry)):
                edits.append(("beacon", address or ""))
                continue
            if block.picture is not None and is_beacon(
                block.picture.url, width=block.picture.px_w, height=block.picture.px_h
            ):
                edits.append(("beacon", address or ""))
                continue
            if address and any(same_photograph(address, kept) for kept in pictures):
                edits.append(("duplicate_picture", address))
                continue
            if address:
                pictures.append(address)
            blocks_out.append(block)
            continue
        kind = _removal(block)
        if kind is None and block.kind == "list":
            kind = _list_removal(block, lists_seen)
        if kind is None:
            blocks_out.append(block)
            continue
        edits.append((kind, block.text or " ".join(block.items)))
        withholds = withholds or (kind == "chrome" and chrome_kind(block.text) == "continue")
    return Body(blocks=_joined_list(blocks_out), edits=tuple(edits), withholds=withholds)


def without_furniture(
    blocks: list[BodyBlock], *, title: str, url: str | None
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
    """
    host = _domain_label(url)
    kept: list[BodyBlock] = []
    edits: list[tuple[BodyEditKind, str]] = []
    headline = _comparable(title)
    for block in blocks:
        text = block.text or " ".join(block.items)
        if headline and block.kind == "heading" and _comparable(text) == headline:
            edits.append(("chrome", text))
            continue
        if host and block.kind == "paragraph" and _about_the_site(text, host):
            edits.append(("chrome", text))
            continue
        kept.append(block)
    return kept, edits


#: The narrowest a picture can be and still stand as an item's own card: a card is drawn a
#: column wide, and a photograph smaller than this is a thumbnail the page made for a list.
CARD_MIN_WIDTH_PX = 300


def card_picture(
    blocks: list[BodyBlock], alt_of: Callable[[str], str | None]
) -> tuple[int, Picture | None]:
    """The body's first photograph that can stand as the item's card, with its index.

    A card picture that is furniture (the writer's face, a rail's listing image) is refused
    (`facts.pictures.is_furniture_alt`), and the story usually still has its own photograph
    inside the body. That one is promoted — it is the same photograph the writer put in the
    article, and the paper prints it once, above the copy. It has to be a picture the junk
    rules accept, landscape or square (a card is a column wide, not a portrait), and at
    least `CARD_MIN_WIDTH_PX` wide as the page states it; nobody guesses a measurement, so a
    picture that states no size cannot be promoted. `(-1, None)` when nothing qualifies.
    """
    for index, block in enumerate(blocks):
        picture = block.picture if block.kind == "image" else None
        if picture is None or not picture.url:
            continue
        if is_beacon(picture.url, width=picture.px_w, height=picture.px_h):
            continue
        if is_furniture_alt(alt_of(picture.url)):
            continue
        if picture.px_w is None or picture.px_w < CARD_MIN_WIDTH_PX:
            continue
        if picture.px_h is not None and picture.px_h > picture.px_w:
            continue
        return index, picture
    return -1, None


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


#: The words that carry no meaning on their own: a preposition is not evidence of a control,
#: and counting them once made every ordinary sentence with two "of"s look like furniture.
_CONNECTORS = frozenset(
    {"in", "of", "and", "for", "to", "with", "the", "a", "an", "on", "at", "by", "is", "it"}
)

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
    words = block.text.split()
    if len(words) <= JOINED_ITEM_WORDS and not block.text.rstrip().endswith(_SENTENCE_END):
        return block.text.strip()
    return None


def _removal(block: BodyBlock) -> BodyEditKind | None:
    """Why this paragraph does not print, or `None` when it is the publisher's prose."""
    if block.kind != "paragraph":
        return None
    if chrome_kind(block.text) is not None:
        return "chrome"
    if page_chrome(block.text) or _polluted(block.text):
        return "chrome"
    return promotion_kind(block.text)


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
        words = [word for word in _label_words(item) if word and not word.isdigit()]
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
        if not flat or len(flat.split()) > NAV_ITEM_WORDS or flat.endswith(_SENTENCE_END):
            return False
        words = [word for word in _label_words(flat) if word and not word.isdigit()]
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


def deck(summary: str, blocks: list[BodyBlock]) -> str | None:
    """The source's summary, as the deck the paper prints above the body.

    A summary that is the page's frame is no summary: on live 2026-11-16 a feed handed
    "<title> - Ars Technica Skip to content Ars Technica home Sections Forum Subscribe
    Search" as its description, and the paper printed it as the italic deck.
    """
    text = " ".join(prose(summary).split())
    if not text or page_chrome(text) or _polluted(text):
        return None
    return text


def dedeck(blocks: list[BodyBlock], deck_text: str | None) -> list[BodyBlock]:
    """The body with the deck's own words taken off its first paragraph.

    A source hands its summary as the deck and opens the copy with the same sentence, so
    printing both says it twice (the mixed mockup: "Audrey Hobert: The Art of Observation",
    "Against Against Handover"). The deck prints and the excerpt starts after it. No word is
    lost, so nothing is recorded: every word still prints, once.

    The comparison is on words as a reader sees them, so a hyphen on one side of a line
    break is not a difference ("co-writing" and "co writing" are two words both ways).
    """
    if not deck_text or not blocks:
        return blocks
    wanted = _comparable(deck_text).split()
    first = blocks[0]
    if not wanted or first.kind != "paragraph":
        return blocks
    said = _comparable(first.text).split()
    if len(said) < len(wanted):
        return blocks[1:] if said == wanted[: len(said)] else blocks
    if said[: len(wanted)] != wanted:
        return blocks
    rest = _after_words(first.text, len(wanted))
    if not rest or page_chrome(rest) or promotion_kind(rest) is not None:
        # What is left after the deck is the page's own line ("… share it in our newsletter"):
        # the deck prints the words, and the plug does not.
        return blocks[1:]
    remainder = BodyBlock(kind="paragraph", text=rest, words=block_words("paragraph", rest, []))
    return [remainder, *blocks[1:]]


def _after_words(text: str, count: int) -> str:
    """The text after its first `count` words as a reader counts them, or "" when none left."""
    seen = 0
    for index, word in enumerate(text.split()):
        seen += len(_comparable(word).split())
        if seen >= count:
            return " ".join(text.split()[index + 1 :]).lstrip(" \t,;:-\u2013\u2014|")
    return ""


#: The longest a briefing row's line may be, in characters: one line of a desk page.
BRIEF_MAX_CHARS = 160

#: The fewest words a line can hold and still say something: "Qwen", "Application" and
#: "Where to Download" are labels, not a line.
BRIEF_MIN_WORDS = 5

#: How many of the body's first paragraphs a line may be taken from.
BRIEF_PARAGRAPHS = 3

#: The labels a briefing line never ends with: they are the wrapper's, not the article's.
BRIEF_LABELS: tuple[str, ...] = (
    "continue reading",
    "read more",
    "read the full story",
    "read the full article",
    "read full article",
    "the full story",
)


def brief(summary: str, title: str, blocks: list[BodyBlock]) -> str | None:
    """The one line a briefing row prints, or `None` when the source offers nothing honest.

    A desk page prints a row as title, one line, source (the sections paper). The line is
    the source's own summary when it states one, and the body's first real paragraph
    otherwise — never the page's furniture, never the title again, and never a wrapper's
    "Continue reading". It is **cut, not written**: the longest whole sentence within
    `BRIEF_MAX_CHARS`, or a word boundary and an ellipsis.
    """
    for candidate in (summary, *_paragraphs(blocks)):
        line = _brief_line(candidate, title)
        if line is not None:
            return line
    return None


def _brief_line(candidate: str, title: str) -> str | None:
    """One candidate as a printable line, or `None` when it is empty, chrome, or the title."""
    flat = " ".join(prose(candidate).split())
    flat = _without_labels(flat)
    flat = _without_title(flat, title)
    if not flat or _polluted(flat):
        return None
    if chrome_kind(flat) is not None or promotion_kind(flat) is not None or page_chrome(flat):
        return None
    if len(flat.split()) < BRIEF_MIN_WORDS:
        return None
    return _cut(flat)


def _without_title(text: str, title: str) -> str:
    """The text with the title taken off its front: a row prints the title once, above it.

    Sources repeat their own headline in the summary (a Substack description, a Hacker News
    entry), and the row would then print it twice.
    """
    key = _comparable(title)
    if not key:
        return text
    comparable = _comparable(text)
    if not comparable.startswith(key):
        return text
    # Walk the original text until as many words as the title holds have gone by. Words are
    # counted the way `_comparable` counts them, so an apostrophe does not add one.
    wanted = len(key.split())
    seen = 0
    for index, word in enumerate(text.split()):
        seen += len(_comparable(word).split())
        if seen >= wanted:
            return _TRIM_START.sub("", " ".join(text.split()[index + 1 :])).strip()
    return ""


def _polluted(text: str) -> bool:
    """Whether a summary opens in the page's own furniture ("Search Sign In Sign in dialog…").

    A source that hands its widget labels in front of the description hands nothing a row
    can print, so the builder falls through to the body's first paragraph instead.
    """
    opening = " ".join(text.split()[:10])
    labels = [
        word for word in _label_words(opening) if word in UI_WORDS and word not in _CONNECTORS
    ]
    if len(labels) >= 3 and len(set(labels)) < len(labels):
        return True  # "Search Sign In Sign in dialog…": the same control, twice
    window = " ".join(text.split()[:14]).casefold()
    return any(phrase in window for phrase in UI_PHRASES)


#: The characters a cut leaves at an edge: separators a page prints between fields.
_TRIM_START = re.compile(r"^[\s|:\u2013\u2014\-,.;!?]+")
_TRIM_END = re.compile(r"[\s|:\u2013\u2014\-,;]+$")


def _without_labels(text: str) -> str:
    """The text without a wrapper's label at its end ("… Continue reading")."""
    low = text.casefold().rstrip(" .!?\u2026")
    for label in BRIEF_LABELS:
        if low.endswith(label):
            return _TRIM_END.sub("", text[: len(text) - len(label)])
    return text


def _comparable(text: str) -> str:
    """A text reduced to comparable words: folded, without punctuation or spacing noise."""
    letters = "".join(char if char.isalnum() else " " for char in text.casefold())
    return " ".join(letters.split())


def _cut(text: str) -> str | None:
    """The text at its last sentence end within the limit, else at a word end with `…`."""
    if len(text) <= BRIEF_MAX_CHARS:
        return text
    window = text[: BRIEF_MAX_CHARS + 1]
    ends = [window.rfind(stop) for stop in (". ", "! ", "? ", "\u2026 ")]
    best = max(ends)
    if best > 0:
        line = text[: best + 1].strip()
        return line or None
    space = text.rfind(" ", 0, BRIEF_MAX_CHARS)
    if space <= 0:
        return None
    return _TRIM_END.sub("", text[:space]) + "\u2026"


def _paragraphs(blocks: list[BodyBlock]) -> list[str]:
    """The body's first real paragraphs, in order: copy, not headings or lists.

    More than one because a page prints its own masthead as the body's first paragraph
    ("The VergeThe Verge logo."): the line a row can print is usually two or three
    paragraphs in, and a source with nothing honest there still gets no line.
    """
    found = [block.text for block in blocks if block.kind == "paragraph" and block.text.strip()]
    return found[:BRIEF_PARAGRAPHS]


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
        sharpness=entry.get("sharpness"),
        contrast=entry.get("contrast"),
        focus_x=entry.get("focus_x"),
        focus_y=entry.get("focus_y"),
        missing=entry.get("missing"),
    )


def _alt(entry: object) -> str | None:
    """A picture block's own alt text, which is where an author portrait says what it is."""
    if not isinstance(entry, dict):
        return None
    value = entry.get("alt")
    return value if isinstance(value, str) else None
