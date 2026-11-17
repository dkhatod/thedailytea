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

import re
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
newsletters newsletter faq posting guidelines policy rss feeds feed dashboard edit post profile
account howdy connecting changelog customize
"""
UI_WORDS = frozenset(_UI_VOCABULARY.split())

#: The longest a label run can be: a control bar, not a paragraph.
UI_LINE_WORDS = 24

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
    if any(phrase in low for phrase in UI_PHRASES):
        return True
    if any(phrase in low for phrase in RIGHTS_PHRASES):
        return True
    if RIGHTS_SIGN in low and len(flat.split()) <= RIGHTS_MAX_WORDS:
        return True
    if _label_run(flat):
        return True
    return _repeated_sentence(flat)


def _label_run(text: str) -> bool:
    """Whether every word of a short paragraph belongs to the vocabulary of controls."""
    words = len(text.split())
    if words > UI_LINE_WORDS or text.endswith(_SENTENCE_END):
        return False
    labels = [word for word in _label_words(text) if word]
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
    blocks: list[BodyBlock] = []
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
            if lead and address and same_picture(address, lead):
                edits.append(("duplicate_picture", address))
                continue
            if block.picture is not None and is_beacon(
                block.picture.url, width=block.picture.px_w, height=block.picture.px_h
            ):
                edits.append(("beacon", address or ""))
                continue
            if address and any(same_picture(address, kept) for kept in pictures):
                edits.append(("duplicate_picture", address))
                continue
            if address:
                pictures.append(address)
            blocks.append(block)
            continue
        kind = _removal(block)
        if kind is None and block.kind == "list":
            kind = _list_removal(block, lists_seen)
        if kind is None:
            blocks.append(block)
            continue
        edits.append((kind, block.text or " ".join(block.items)))
        withholds = withholds or (kind == "chrome" and chrome_kind(block.text) == "continue")
    return Body(blocks=blocks, edits=tuple(edits), withholds=withholds)


def _removal(block: BodyBlock) -> BodyEditKind | None:
    """Why this paragraph does not print, or `None` when it is the publisher's prose."""
    if block.kind != "paragraph":
        return None
    if chrome_kind(block.text) is not None:
        return "chrome"
    if page_chrome(block.text):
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
    if len(items) < NAV_MIN_ITEMS or any(len(item.split()) > NAV_ITEM_WORDS for item in items):
        return None
    sections = sum(1 for item in items if item in NAV_SECTIONS)
    return "chrome" if sections * 3 >= len(items) * 2 else None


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
    """The source's summary, when the body does not already open with it."""
    text = " ".join(prose(summary).split())
    if not text:
        return None
    opening = _opening(blocks)
    if opening and (opening.startswith(text) or text.startswith(opening)):
        return None
    return text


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
    head = _label_words(" ".join(text.split()[:6]))
    if sum(1 for word in head if word in UI_WORDS) >= 3:
        return True
    opening = " ".join(text.split()[:14]).casefold()
    return any(phrase in opening for phrase in UI_PHRASES)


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
    found = [
        block.text
        for block in blocks
        if block.kind == "paragraph" and block.text.strip()
    ]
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
    )
