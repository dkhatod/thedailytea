"""Single-line and list signals that a fetched body is the page's own frame.

A line is a label, a weld, a credit or a rail title; a list is a menu or a numbered
rail. Each predicate reads the shared vocabulary in `chrome_vocab` and the paragraph
helpers in `body_chrome`. Runs of lines, shelves and the short-entry floor belong to
`page_frame`; block order and `BodyEdit` records belong to `body`.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .body_chrome import SENTENCE_END, UI_WORDS, _welded, label_words
from .chrome_vocab import RAIL_PREFIXES, RAIL_TITLES, UI_PHRASES, UI_VERBS

#: jusText's short-block classifier, at our measure: a long "label" is a headline, and a
#: headline in the body is caught by its rail heading, not by this rule.
LABEL_MAX_WORDS = 7

#: A control's phrase convicts a line this short; "Read more about the harbour board's
#: plan" is a sentence that mentions the control and stays (pinned by DK0450).
LABEL_PHRASE_WORDS = 5

#: A paragraph run shorter than this is the writer's (a sign-off, a pull quote).
RUN_MIN = 3

#: A menu needs three items: two labels are a button and its partner, not a menu.
MENU_MIN_ITEMS = 3

#: A widget join is a line, not a paragraph (the longest measured is 13 words).
WIDGET_MAX_WORDS = 24

#: An address, as a page prints it; it carries dots and marks that are not a join.
_URL = re.compile(r"\S+://\S+")


#: The words a page puts before a picture's credit. One list, read by the credit that stands
#: alone under a picture (`credit_only`) and by the credit a figure's caption states.
CREDIT_WORDS = (
    r"(?:image|images|photograph|photographs|photo|photos|illustration|illustrations"
    r"|credit|credits|video|getty images?)"
)

#: A credit that stands alone under a picture: the page's attribution, not a sentence.
_CREDIT = re.compile(
    rf"^{CREDIT_WORDS}\s*[:\-\u2013\u2014]\s*\S",
    re.IGNORECASE,
)

CREDIT_MAX_WORDS = 8

#: The stop words prose uses and a menu does not (jusText's list, trimmed to the ones a
#: short English line carries). A label has none of them.
FUNCTION_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "just",
        "like",
        "may",
        "me",
        "might",
        "more",
        "most",
        "must",
        "my",
        "no",
        "not",
        "of",
        "on",
        "one",
        "or",
        "our",
        "out",
        "over",
        "said",
        "say",
        "says",
        "she",
        "should",
        "so",
        "some",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "up",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    ]
)


#: A shelf's block is a headline, a label or a credit: it ends no sentence and is short.
SHELF_MAX_WORDS = 60


def _ui_seam(word: str) -> bool:
    """Whether a token welds two labels together through a UI verb: "SportsExpand"."""
    for index in range(1, len(word)):
        if not word[index - 1].islower() or not word[index].isupper():
            continue
        head = word[:index]
        tail = re.match(r"[A-Z][a-z]*", word[index:])
        if head and tail is not None and tail.group(0).casefold() in UI_VERBS:
            return True
    return False


def label(text: str) -> bool:
    """Whether a block is a control's label rather than the writer's line.

    Short, no sentence end, no function word, and printed the way a label is printed
    (a capital, an ALL-CAPS word). A page control's phrase, or a weld through a UI verb,
    convicts on its own: "See all sports", "GadgetsCloseGadgets", "FollowFollow".
    """
    flat = " ".join(text.split())
    tokens = flat.split()
    if not tokens or len(tokens) > LABEL_MAX_WORDS:
        return False
    if flat.rstrip().endswith(SENTENCE_END):
        return False
    # A row with a field and its value ("Time: Saturday, 3:00 PM", "Contact: Ana") is a
    # listing's own line; a page's control never prints a colon inside it.
    if ":" in flat:
        return False
    low = flat.casefold()
    if len(tokens) <= LABEL_PHRASE_WORDS and any(phrase in low for phrase in UI_PHRASES):
        return True
    if any(_welded(token) and _ui_seam(token) for token in tokens):
        return True
    if any(char.isdigit() for char in flat):
        return False
    bare = [token.casefold().strip(".,:;!?\"'()\u2018\u2019\u201c\u201d") for token in tokens]
    if any(word in FUNCTION_WORDS for word in bare):
        return False
    return any(token[:1].isupper() for token in tokens)


def widget_join(text: str) -> bool:
    """Whether a line carries two labels welded by the page: a widget, never a sentence.

    Three seams make it: a lower→upper weld through a UI verb ("FollowFollow"), two
    sentences printed without the space between them ("next?see all updates"), and the
    "Part Of<story>" banner a page prints above a grouped story. A line is judged, so a
    long paragraph keeps its typography.
    """
    flat = " ".join(text.split())
    if not flat or len(flat.split()) > WIDGET_MAX_WORDS:
        return False
    low = flat.casefold()
    if low.startswith("part of") and "see all" in low:
        return True
    # A page prints two sentences without the space between them; a web address's dots
    # and query marks are not that join, so the addresses go before the test.
    if re.search(r"[!?][a-z]", _URL.sub(" ", flat)) is not None:
        return True
    return any(_ui_seam(token) for token in flat.split())


#: A joined rail runs several headlines and their bylines together: "…agoRobert Pattinson
#: is Amazon's first James BondNov 15". Two lower→upper welds in a line with no sentence
#: end are a page join; "iPhone and YouTube" is a whole sentence and stays.
JOINED_RAIL_WORDS = 60

JOINED_RAIL_SEAMS = 2


def joined_rail(text: str) -> bool:
    """Whether a line welds several headlines (and their bylines) into one paragraph.

    Two welds with no sentence end are a join; three welds are a join even where the
    block ends a sentence, because a mega-rail's last item carries the site's own logo
    ("…notebooksVideo<Site><Site> logo."). A prose sentence that happens to name two
    CamelCase products never reaches three.
    """
    flat = " ".join(text.split())
    if not flat or len(flat.split()) > JOINED_RAIL_WORDS:
        return False
    seams = sum(1 for token in flat.split() if _welded(token))
    if seams >= JOINED_RAIL_SEAMS + 1:
        return True
    return seams >= JOINED_RAIL_SEAMS and not flat.rstrip().endswith(SENTENCE_END)


#: A publisher's ownership notice: the company's own words about itself, not the story.
_ENTITY = re.compile(r"\b(?:llc|inc\.|ltd\.?|gmbh|plc|pty ltd|corporation)\b", re.IGNORECASE)

_OWNERSHIP = ("a part of", "is part of", "a subsidiary of", "is a division of")

COMPANY_NOTE_WORDS = 30


def company_note(text: str) -> bool:
    """Whether a short line states who owns the publisher, in a legal entity's words."""
    flat = " ".join(text.split())
    if not flat or len(flat.split()) > COMPANY_NOTE_WORDS:
        return False
    low = flat.casefold()
    if _ENTITY.search(flat) is None:
        return False
    return any(phrase in low for phrase in _OWNERSHIP)


def credit_only(text: str) -> bool:
    """Whether a block is a picture's attribution and nothing else.

    "Image: The Verge" is the page's credit; a sentence that happens to name its
    photographer is the writer's and stays.
    """
    flat = " ".join(text.split())
    if not flat or len(flat.split()) > CREDIT_MAX_WORDS:
        return False
    if flat.rstrip().endswith(SENTENCE_END):
        return False
    return _CREDIT.match(flat) is not None


def rail_heading(text: str) -> bool:
    """Whether a heading is the page's rail title, not the article's own section head.

    Exact titles only: "Related" is a rail, "Related work" is the writer's. A "More in …"
    heading is the page's whatever follows it: a shelf of other stories is that shelf's.
    """
    flat = " ".join(text.split())
    low = flat.casefold().strip(": ")
    if low in RAIL_TITLES:
        return True
    return any(low.startswith(prefix) for prefix in RAIL_PREFIXES)


def carries_control(text: str) -> bool:
    """Whether an item carries one of the page's own controls, not just a capital."""
    low = text.casefold()
    if any(phrase in low for phrase in UI_PHRASES):
        return True
    if any(_ui_seam(token) for token in text.split()):
        return True
    return any(word in UI_WORDS for word in label_words(text) if word)


def menu_items(items: Sequence[str]) -> bool:
    """Whether a list is the page's menu: mostly labels, one of them a control.

    Three items or more, at least half of them labels, and at least one label that is a
    control the page prints. The control is the second fact that keeps a real list of
    names and a real ingredient list: "Alice / Bob / Carol" and "2 tbsp olive oil / 1
    onion / Salt" are labels too, and neither has a control.
    """
    flat = [" ".join(str(item).split()) for item in items if str(item).strip()]
    if not flat:
        return False
    if len(flat) == 1 and len(flat[0].split()) <= 4 and carries_control(flat[0]):
        # A page that prints its whole sign-in row as one item still prints a control.
        return True
    if len(flat) == 2 and all(
        carries_control(item) and len(item.split()) <= 3 and not item.endswith(SENTENCE_END)
        for item in flat
    ):
        return True
    if len(flat) < MENU_MIN_ITEMS:
        return False
    labels = sum(1 for item in flat if label(item))
    if labels < MENU_MIN_ITEMS or labels * 2 < len(flat):
        return False
    return any(carries_control(item) for item in flat)


# --- the list rules this module took over from `facts.body` ------------------------
#
# They are the same judgment (is this list the page's menu?) and one call answers it.
# `facts.body.list_removal` is the orchestrator's name for the same function.

#: A rail item's rank, as a site numbers its most-read list: "1. ", "2) ".
RAIL_ITEM = re.compile(r"^\d{1,2}\s*[.)]\s+\S")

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


def list_removal(items: Sequence[str], seen: list[tuple[str, ...]]) -> str | None:
    """Why a list is the site's menu rather than the article's list, or `None`.

    `seen` is every list before this one in the same body, which the menus of a fetched
    page repeat (a section bar printed twice, a footer once).
    """
    flat = tuple(flatten(item) for item in items if str(item).strip())
    if not flat:
        return None
    numbered = any(any(char.isdigit() for char in item) for item in flat)
    repeated = len(flat) >= NAV_MIN_ITEMS and not numbered and any(flat == other for other in seen)
    seen.append(flat)
    if repeated:
        return "chrome"
    if len(flat) >= 2 and all(item in NAV_SECTIONS for item in flat):
        return "chrome"
    if label_list(items):
        return "chrome"
    if site_menu(items):
        return "chrome"
    if numbered_rail(items):
        return "chrome"
    if menu_items(items):
        return "chrome"
    if len(flat) < NAV_MIN_ITEMS or any(len(item.split()) > NAV_ITEM_WORDS for item in flat):
        return None
    sections = sum(1 for item in flat if item in NAV_SECTIONS)
    return "chrome" if sections * 3 >= len(flat) * 2 else None


def label_list(items: Sequence[str]) -> bool:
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
    *only* labels (`label_list`); it is **at least half** the page's own words, with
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


def numbered_rail(items: Sequence[str]) -> bool:
    """Whether a list is a site's ranked rail: "1. Vulcan rocket fails…" to five.

    The shape is general: every item opens with a rank, and no item ends a sentence, which
    is how a rail of headlines reads and how a recipe's numbered steps do not.
    """
    if len(items) < NAV_MIN_ITEMS:
        return False
    for item in items:
        match = RAIL_ITEM.match(" ".join(str(item).split()))
        if match is None or str(item).rstrip().endswith((".", "!", "?")):
            return False
    return True


def flatten(text: str) -> str:
    """A menu label as one comparable string: folded, `&` spelled, punctuation gone."""
    folded = str(text).casefold().replace("&", " and ")
    return " ".join("".join(char if char.isalnum() else " " for char in folded).split())
