"""Identify page furniture embedded in article text."""

from __future__ import annotations

import itertools
import re
from collections.abc import Sequence
from typing import Any

from .chrome_vocab import FEED_CHROME_PHRASES, POINTER_LABELS, UI_PHRASES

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

#: The page's own controls come from `chrome_vocab`, where the feed's separate table
#: lives too. One name for one vocabulary: an alias here had made every rights and
#: consent link invisible to `page_chrome` (TASK-DK0490). A feed's stock phrases
#: convict a paragraph anywhere; a page's short controls convict only a label line,
#: because prose says "the part of a link" and "cookies before consent".

UI_PHRASE_LINE_WORDS = 14

UI_PHRASE_FUNCTION_CAP = 0.35


_UI_VOCABULARY = """
sign in out log login logout subscribe subscriber subscribers subscription subscriptions
follow notifications notification search share print customize preferences settings text
story size small standard large wide link links gift orange only theme dark light system day night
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
    if any(phrase in low for phrase in FEED_CHROME_PHRASES) or _ui_phrase_line(flat, low):
        return True
    if pointer_line(flat):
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
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},\s+\d{4},?\s+"
    r"\d{1,2}:\d{2}\s*(?:am|pm)\b",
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


def _ui_phrase_line(flat: str, low: str) -> bool:
    """Whether short page controls, not prose, carry one of the shared UI phrases.

    The phrase alone only locates a possible control (evidence discipline, class 12):
    a sentence about the part of a URL or about cookies before consent shares it.
    A sentence end or the glue of prose refuses those; a rights link does neither.
    """
    words = flat.split()
    if not words or len(words) > UI_PHRASE_LINE_WORDS:
        return False
    if any(mark in flat for mark in SENTENCE_END):
        return False
    bare = [word.strip('.,:;!?()[]"').casefold() for word in words]
    if sum(1 for word in bare if word in _CONNECTORS) > len(words) * UI_PHRASE_FUNCTION_CAP:
        return False
    # "Read more" is also the source's own wording. Only a label made from the
    # page's control vocabulary is furniture; a sentence that names something else
    # stays (facts.clean's whole-label rule).
    if low.startswith("read more "):
        rest = flat[len("read more ") :].strip()
        labels = [word for word in label_words(rest) if word and word not in _CONNECTORS]
        return bool(labels) and all(word in UI_WORDS for word in labels)
    return any(phrase in low for phrase in UI_PHRASES)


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
        "home",
        "about",
        "contact",
        "us",
        "news",
        "sections",
        "subscribe",
        "now",
        "sign",
        "in",
        "search",
        "comments",
        "forum",
        "latest",
        "most",
        "popular",
        "notifications",
        "newsletter",
        "newsletters",
        "podcasts",
        "video",
        "videos",
        "politics",
        "world",
        "business",
        "sports",
        "opinion",
        "technology",
        "gadgets",
        "apps",
        "reviews",
        "feature",
        "portfolio",
        "blog",
        "projects",
        "listen",
        "watch",
        "my",
        "account",
        "follow",
        "share",
        "print",
        "settings",
        "text",
        "size",
        "small",
        "standard",
        "large",
        "dark",
        "light",
        "system",
        "menu",
        "rss",
        "feeds",
        "archive",
        "more",
        "from",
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
    return len(flat) <= 120 and crumb_joins(flat) >= 2 and not flat.rstrip().endswith(SENTENCE_END)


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
    labels = [word for word in label_words(opening) if word in UI_WORDS and word not in _CONNECTORS]
    if len(labels) >= 3 and len(set(labels)) < len(labels):
        return True  # "Search Sign In Sign in dialog…": the same control, twice
    # Only a feed's whole stock phrase convicts a paragraph here. A page's short
    # controls are judged as a label line by `page_chrome`; testing them against the
    # opening words of prose would delete any paragraph beginning "Part of …".
    window = " ".join(text.split()[:UI_PHRASE_LINE_WORDS]).casefold()
    return any(phrase in window for phrase in FEED_CHROME_PHRASES)


# --- the furniture that reads as a truncated cut (TASK-DK0463) -------------------
#
# The preview cut is honest now, and that exposed the next lie: on 200 unique open-corpus
# articles, every cut that read as truncation stood in front of a block the source's page
# had printed, not the writer. Four shapes carry it, and none of them is a site's name:
#
# - **a byline widget.** "by Jess WeatherbedClose": a writer's byline with the control that
#   dismisses the module welded to the last word. The weld is what convicts — "by Ruth
#   Close" is a writer whose surname is Close and stays.
# - **an app promo.** "Download the CNN App Politics 3 min read": a line that tells the
#   reader to install the publisher's app, with the section and read time glued behind it.
#   It lives in `facts.clean.promotion_kind`, which already owns a call to action.
# - **a speaker-bio panel.** Two or more lines in a row, each a person's name, a dash, and
#   the role the page prints beside them. One such line can be the writer attributing a
#   quotation; a run of them with no sentence in any is the panel.
# - **a rundown.** A week's items printed one paragraph per line, each opening with a
#   weekday and an arrow. Its words are the publisher's and stay: it is joined into one
#   list, which `facts.breaks` already refuses to cut inside, so no reader meets it as
#   broken prose.
#
# Measured over the open corpus (322 unique items, ids only in `evidence/r11-clean2`): the
# existing `chrome_kind`/`promotion_kind` rules caught 0 of the 156 best cuts' neighbours;
# the byline widget stands in front of 6 of them, the rundown 2.

BYLINE_CLOSE_WORDS = 8


def byline_close_line(text: str) -> bool:
    """Whether a short paragraph is a writer's byline welded to a dismiss control.

    "by Jess WeatherbedClose" is the page's author module, not the article. The control is
    glued to the name, which is why the weld is required: a byline of "by Ruth Close" is a
    writer and is kept.
    """
    words = text.split()
    if not 2 <= len(words) <= BYLINE_CLOSE_WORDS or words[0].casefold() != "by":
        return False
    if not words[-1].endswith("Close"):
        return False
    return any(_welded(word) for word in words[1:])


CREDIT_LINE_WORDS = 20

CREDIT_NAME_WORDS = 5

CREDIT_PANEL_MIN_LINES = 2

#: What separates a person's name from the role a page prints beside it.
_CREDIT_SEP = re.compile(r"\s+[-\u2013\u2014]\s+")

#: A byline's particles, which a page prints in lower case: "Lara de Wit".
_NAME_PARTICLES = frozenset({"de", "del", "der", "di", "da", "van", "von", "bin", "al"})


def credit_line(text: str) -> bool:
    """Whether a short sentence-less line is a person's name and the role printed beside it.

    "Rumman Chowdhury - former US Science Envoy for AI and CEO of Humane Intelligence" is a
    speaker panel's line. A sentence that happens to carry a dash is not: its words before
    the dash are too many, or not a name (an all-capitals shout, a number, a verb).
    """
    flat = " ".join(text.split())
    words = flat.split()
    if not words or len(words) > CREDIT_LINE_WORDS:
        return False
    if flat.rstrip().endswith(SENTENCE_END):
        return False
    match = _CREDIT_SEP.search(flat)
    if match is None:
        return False
    name = flat[: match.start()].split()
    if not 1 <= len(name) <= CREDIT_NAME_WORDS:
        return False
    if not all(_name_word(word) for word in name):
        return False
    # The words after the dash describe the person: a headline is capitalised throughout.
    role = flat[match.end() :].split()
    return any(word[:1].islower() for word in role)


def _name_word(word: str) -> bool:
    """Whether one word of a person's name is printed the way a name is printed.

    A name is capitalised and is not a shout, an initialism or a number: "OMG THIS
    WORKED" and "1.0 (12 October 2026)" are neither.
    """
    bare = word.strip("'\"\u2018\u2019\u201c\u201d()")
    if not bare or not bare[0].isalpha():
        return False
    if len(bare) > 1 and bare.isupper():
        return False
    return bare[0].isupper() or bare.casefold() in _NAME_PARTICLES


def credit_panel(lines: Sequence[str]) -> bool:
    """Whether consecutive lines are a speaker panel: every line a name and a role."""
    return len(lines) >= CREDIT_PANEL_MIN_LINES and all(credit_line(line) for line in lines)


NAME_LINE_WORDS = 4

#: The role a page prints under a name, in a line that opens mid-sentence ("is a news
#: writer focused on …"). Lower case at the head is what convicts: prose opens with a
#: capital, and a page that split its author module leaves the fragment behind.
_BIO_OPEN = re.compile(r"^(?:is|was)\s+(?:a|an|the)\b")

BIO_LINE_WORDS = 90


def name_line(text: str) -> bool:
    """Whether a short paragraph is a person's name and nothing else: "Jess Weatherbed"."""
    flat = " ".join(text.split())
    words = flat.split()
    if not 1 < len(words) <= NAME_LINE_WORDS or flat.rstrip().endswith(SENTENCE_END):
        return False
    return all(_name_word(word) for word in words)


def bio_line(text: str) -> bool:
    """Whether a paragraph continues a name the page printed above it: "is a news writer…"."""
    flat = " ".join(text.split())
    return len(flat.split()) <= BIO_LINE_WORDS and _BIO_OPEN.match(flat) is not None


def person_panel(before: str, text: str) -> bool:
    """Whether two consecutive paragraphs are the page's module about one person.

    The name line and the role line the page split apart are one panel: "Jess Weatherbed"
    then "is a news writer focused on creative industries…". A name line alone is a
    letter's sign-off and stays, and a paragraph about a person that opens with a capital
    is the article's own sentence and stays too.
    """
    return name_line(before) and bio_line(text)


RUNDOWN_MAX_WORDS = 25

_RUNDOWN_LINE = re.compile(
    r"^\s*(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday"
    r"|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)s?\s*"
    r"(?:\u2192|->|>|:\s|\u2014|-)\s+\S",
    re.IGNORECASE,
)


def rundown_line(text: str) -> bool:
    """Whether a line is one row of a week's rundown: a weekday, an arrow, an item.

    "Friday \u2192 HBO, A24 Collab On '80s IP" is one row. The row's words are the publisher's
    own and are kept: the body joins consecutive rows into one list, so no cut falls
    between them and a reader meets them as the rundown they are.
    """
    flat = " ".join(text.split())
    return (
        len(flat.split()) <= RUNDOWN_MAX_WORDS
        and not flat.rstrip().endswith(SENTENCE_END)
        and _RUNDOWN_LINE.match(flat) is not None
    )


#: A block under this many words is never judged as "not text": a short line of symbols is
#: a symbol (a formula, a rating, an arrow), and languages written without spaces count one
#: word per line (`facts.words`).
NOT_TEXT_MIN_WORDS = 100

#: A block whose letters and spaces are less than this share is not a language: it is bytes
#: an extractor typed as paragraphs. Measured on the open corpus: 4,136 prose blocks of 20+
#: words have a letter share from 0.675 up, median 0.966; the one corrupt body's 14 blocks
#: sit at 0.316-0.476.
NOT_TEXT_MAX_LETTERS = 0.60


def not_text(text: str) -> dict[str, Any] | None:
    """Why a long block is not language at all, or `None` when it is.

    The reason is `{code, params}` — the shape a reasoned decision takes (ADR-0088 a10
    Hard invariants) — so a caller can record why it refused the text beside the removal.
    """
    flat = " ".join(text.split())
    words = len(flat.split())
    if words < NOT_TEXT_MIN_WORDS:
        return None
    letters = sum(1 for char in flat if char.isalpha() or char.isspace()) / len(flat)
    if letters >= NOT_TEXT_MAX_LETTERS:
        return None
    return {"code": "mostly_non_language", "params": {"letters": round(letters, 3), "words": words}}


# --- the page's pointer to the rest of the story -------------------------------------
#
# A feed that carries only a teaser prints its last line as the page's own instruction to
# leave: "Read the full story at The Verge." It is a whole paragraph of one sentence, so
# the excising cut (`chrome_cut._page_sentence`) never examined it -- that cut needs a
# second sentence to have something left. 11 paragraphs a day printed it on each of the
# four measured nights (BRIEF-FX2 §1), always the same shape.

#: The longest a page's pointer can be. A pointer names where the story continues; it does
#: not argue. The measured shape is 7 words.
POINTER_MAX_WORDS = 16

#: A determiner opens a description, never an instruction: "The full story is long" is the
#: writer describing, "Read the full story" is the page pointing.
_DETERMINERS = frozenset({"the", "a", "an"})

#: The one word a page uses to point at its own link without naming it.
_LINK_PRONOUNS = frozenset({"here"})

#: The words a page puts between its pointer label and the name the story continues at: a
#: place, or the road to it ("read more at The Verge", "read more from Vox"). A
#: comparison ("read more than I had in years") is the writer's, so it opens nothing.
_DESTINATION_LEADS = frozenset({"at", "on", "in", "from", "via"})

#: Where one sentence stops: a full stop, a question mark or an exclamation mark before a
#: space or the end. A dot inside a word ("example.com") stops nothing.
_SENTENCE_STOP = re.compile(r"[.!?](?=\s|$)")


def pointer_line(text: str) -> bool:
    """Whether the whole paragraph is the page's instruction to read the story elsewhere.

    Four facts, and none of them names a site, an outlet or a phrase list of its own:

    - it prints **one sentence** and that sentence ends the paragraph: a second sentence is
      the article, and a colon says the content it introduces is still to come ("Read more
      about US intervention in Venezuela:" is a list's introduction, not the page's line);
    - it is **short** (`POINTER_MAX_WORDS`);
    - it opens with a **pointer label** (`chrome_vocab.POINTER_LABELS`, the one list a brief
      already trims a summary with), and that label opens with a verb;
    - the label is followed by a **destination**: a name, an address, or the word that points
      at the link, introduced by a word of place. "Read more books this year." is advice and
      stays.
    """
    flat = " ".join(text.split())
    words = flat.split()
    if not words or len(words) > POINTER_MAX_WORDS:
        return False
    if not flat.endswith((".", "!", "?")):
        return False
    if len(_SENTENCE_STOP.findall(flat)) != 1:
        return False
    low = flat.casefold()
    label = next((label for label in POINTER_LABELS if low.startswith(f"{label} ")), None)
    if label is None or label.split()[0] in _DETERMINERS:
        return False
    return _names_a_destination(flat[len(label) :])


def _names_a_destination(rest: str) -> bool:
    """Whether the words after a pointer label name where the story continues.

    A destination arrives through a word of place ("at The Verge", "on example.com") or
    is the pronoun that stands for the link ("here"). A comparison names nothing: "Read
    more than I had in years." is one sentence, short and capitalised, and every word of
    it is the writer's. A determiner closes no destination either ("Read more in the
    appendix."): the page points at a name, not at a description.
    """
    words = rest.split()
    if not words:
        return False
    lead = words[0].casefold().strip(".,;:!?\"'()[]")
    if lead in _LINK_PRONOUNS:
        return True
    if lead not in _DESTINATION_LEADS or len(words) < 2:
        return False
    tail = words[1:]
    if any("." in word.strip(".,;:!?\"'()[]") or "://" in word for word in tail):
        return True  # an address: "on example.com"
    return any(word[:1].isupper() for word in tail)  # a name: "at The Verge"
