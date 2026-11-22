"""Identify page furniture embedded in article text."""
from __future__ import annotations

import itertools
import re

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


UI_LINE_WORDS = 24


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


RAIL_TITLE_MAX_WORDS = 6


SENTENCE_END = (".", "!", "?", "\u2026", ":")


RIGHTS_PHRASES: tuple[str, ...] = ("all rights reserved", "all rights are reserved")


RIGHTS_SIGN = "\u00a9"


RIGHTS_MAX_WORDS = 60


REPEAT_MIN_WORDS = 8


REPEAT_MAX_WORDS = 90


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
    if _label_run(flat) or _byline(flat) or _repeated_phrase(flat) or polluted(flat):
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
    if text.rstrip().endswith(SENTENCE_END):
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


_BYLINE_DATE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},\s+\d{4}"
    r"\s+\d{1,2}:\d{2}\s*(?:am|pm)\b",
    re.IGNORECASE,
)


BYLINE_MAX_WORDS = 25


REPEAT_PHRASE_WORDS = 5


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
    if words > UI_LINE_WORDS or text.endswith(SENTENCE_END):
        return False
    labels = [word for word in label_words(text) if word]
    # A count is furniture beside a label ("100 Comments Comments Forum view"): a bare
    # number explains nothing on its own, so it neither convicts nor absolves the line.
    labels = [word for word in labels if not word.isdigit()]
    return bool(labels) and all(word in UI_WORDS for word in labels)


def label_words(text: str) -> list[str]:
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


_CONNECTORS = frozenset(
    {"in", "of", "and", "for", "to", "with", "the", "a", "an", "on", "at", "by", "is", "it"}
)



# --- the shapes the r11 corpus mining found -------------------------------------
#
# A logo welded to itself, a row of crumbs, a doubled byline, a page navigation row
# and a trailing footnote arrow are all the source's frame, not the writer's words.
# The logo needs a second fact: a line that merely resembles a masthead can be the
# writer's words, so its brand has to match a name the source states or its domain.

LOGO_LINE = re.compile(r"^(?P<name>[A-Za-z][A-Za-z0-9 .'-]{0,38}?)\1\s+logo\.\s*$", re.I)

CRUMB_JOIN = re.compile(r"(?<![a-z0-9:])[a-z][a-z0-9-]*//[a-z][a-z0-9-]*", re.I)

BACKREF_END = re.compile(r"\s*(\u21a9\ufe0e?|\u21a9\ufe0f|\u21a6)\s*$")

DOUBLED_AUTHOR_LINE = re.compile(r"^(by\s+.{3,}?)\s+\1\s*$", re.I)

NAV_LINE_WORDS = frozenset(
    [
        "home", "about", "contact", "us", "news", "sections", "subscribe", "now",
        "sign", "in", "search", "comments", "forum", "latest", "most", "popular",
        "notifications", "newsletter", "newsletters", "podcasts", "video", "videos",
        "politics", "world", "business", "sports", "opinion", "technology", "gadgets",
        "apps", "reviews", "feature", "portfolio", "blog", "projects", "listen", "watch",
        "my", "account", "follow", "share", "print", "settings", "text", "size", "small",
        "standard", "large", "dark", "light", "system", "menu", "rss", "feeds",
        "archive", "more", "from",
    ]
)

NAV_LINE_MIN_WORDS = 3

NAV_LINE_MAX_WORDS = 14


def logo_name(text: str) -> str | None:
    """The brand a whole short line names as its own logo, or `None`.

    "HarbourHarbour logo." is a masthead; a sentence about a logo does not have
    the welded name and whole-line shape.
    """
    flat = " ".join(text.split())
    if len(flat) > 60:
        return None
    match = LOGO_LINE.match(flat)
    return match.group("name").strip() if match is not None else None


def _identity_key(name: str) -> str:
    """A name folded for comparison: "The Verge" and "theverge" are one brand."""
    return "".join(char for char in name.casefold() if char.isalnum())


def named_logo_line(text: str, *, names: tuple[str, ...] = ()) -> bool:
    """Whether a masthead-shaped line names a publisher the source itself names.

    The shape alone is not evidence: an unknown source can print the same words as
    its own prose. A stated name or the literal domain label makes the line a logo.
    """
    brand = logo_name(text)
    if not brand:
        return False
    key = _identity_key(brand)
    return any(key == _identity_key(name) for name in names if name)


def crumb_joins(text: str) -> int:
    """How many `word//word` crumbs a line carries, excluding URL schemes."""
    return len(CRUMB_JOIN.findall(" ".join(text.split())))


def crumb_line(text: str) -> bool:
    """Whether a short unpunctuated line is a site's navigation crumbs.

    One join can be an editorial notation; two welded joins with no sentence are
    the page's own path. A spaced `North // South` in prose is not one.
    """
    flat = " ".join(text.split())
    return (
        len(flat) <= 120
        and crumb_joins(flat) >= 2
        and not flat.rstrip().endswith(SENTENCE_END)
    )


def crumb_suffix(text: str) -> str:
    """The crumbs a deck carries at its tail, or "" when the deck is prose.

    A feed's description may open with the writer's standfirst and end with the
    page's own `about//portfolio//blog` row; only that row goes.
    """
    flat = " ".join(text.split())
    joins = list(CRUMB_JOIN.finditer(flat))
    if len(joins) < 2:
        return ""
    tail = flat[joins[0].start() :]
    if len(tail.split()) > 24 or any(char in tail for char in ".!?"):
        return ""
    if crumb_joins(tail) < 2:
        return ""
    return tail


def backref_mark(text: str) -> str:
    """A trailing footnote arrow on one note, or "" when the note is prose."""
    match = BACKREF_END.search(text)
    return match.group(1) if match is not None else ""


def doubled_author_line(text: str) -> bool:
    """Whether a short paragraph repeats the same `by name` twice."""
    flat = " ".join(text.split())
    return len(flat.split()) <= 12 and DOUBLED_AUTHOR_LINE.match(flat) is not None


def navigation_line(text: str) -> bool:
    """Whether a short unpunctuated line is the page's navigation row.

    A label alone can be editorial; a row of three or more menu words with no
    sentence is the frame. The same words inside a sentence stay (evidence
    discipline, label outranks evidence).
    """
    flat = " ".join(text.split())
    tokens = [word for word in label_words(flat) if word and word not in _CONNECTORS]
    if not NAV_LINE_MIN_WORDS <= len(tokens) <= NAV_LINE_MAX_WORDS:
        return False
    if flat.rstrip().endswith(SENTENCE_END):
        return False
    return sum(word in NAV_LINE_WORDS for word in tokens) >= NAV_LINE_MIN_WORDS


def polluted(text: str) -> bool:
    """Whether a summary opens in the page's own furniture ("Search Sign In Sign in dialog…").

    A source that hands its widget labels in front of the description hands nothing a row
    can print, so the builder falls through to the body's first paragraph instead.
    """
    opening = " ".join(text.split()[:10])
    labels = [
        word for word in label_words(opening) if word in UI_WORDS and word not in _CONNECTORS
    ]
    if len(labels) >= 3 and len(set(labels)) < len(labels):
        return True  # "Search Sign In Sign in dialog…": the same control, twice
    window = " ".join(text.split()[:14]).casefold()
    return any(phrase in window for phrase in UI_PHRASES)
