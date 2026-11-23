"""The source's words, less the wrappers a feed prints around them.

Two cleanups live here, and both remove only what is not the publisher's prose:

- **HTML entities.** A feed escapes its punctuation (`can&#8217;t`), and the
  article prints that escape as text unless it is decoded. `html.unescape` is the
  standard library's own table, so the paper borrows the browser's answer rather
  than keeping a second one.
- **Feed chrome.** A paragraph that is a link label — "Comments", "Read full
  article" — is navigation furniture the publisher prints around the article, not
  a sentence the publisher wrote (`harness-local/agent-workflow/evidence/
  manager-review-real-heavy.md`, item 2). It is matched as a **whole paragraph**,
  case-insensitively: "Read more about the harbour board" is the source's own
  wording and stays.

The labels are one table so that a new one is one line, and they carry the family
they belong to because the two families are two different facts. A `link` label
points at a section beside the article and says nothing about the text. A
`continue` label says the text above it is not all of it, so a body that ends in
one is an **excerpt** and never prints as the article (`facts.body.extent`, design
§6.2). Measured on the four real corpus days (16 November 2026): 17 of 27 RSS
items end in "Read full article" then "Comments" — the source's own word that it
withheld the text — and no other item carries chrome.

A **promotion** is the second table, and it is the description's, not the feed's
(`harness-local/agent-workflow/evidence/manager-review-real-2.md`, item 2). Three
shapes make a paragraph a promotion, because one is not enough: the paragraph
**opens with a call to action** ("Subscribe to our channel…", "Watch the full
episode…"), it **asks the reader to install the publisher's app** ("Download the CNN
App Politics 3 min read"), or it carries a **plug phrase** ("wherever you get your
podcasts") and is a line rather than prose, under `PROMO_LINE_WORDS`. The length
guard is what keeps a real paragraph: a 66-word paragraph about a guest who hosts a
podcast is the article, and it stays. Measured on the corpus: 33 paragraphs match,
of which the prose ones are all over 40 words.

A third shape leaves nothing to print: a paragraph that is **mostly a bare link**
— under `LINK_LABEL_WORDS` words beside its addresses — is a way out of the
article, not a paragraph of it.

**The characters are untrusted too.** A page written for a browser carries bytes
that no column and no face will take: a NUL breaks `jsonb`, a byte-order mark has
no advance in the paper's type, a zero-width space hides inside a word. `readable`
is the one sanitiser, applied to every text the builder states (`facts/body`,
`facts/build`):

- control characters (C0, C1) go, except a tab and a newline, which are spacing a
  source may write;
- format characters (Unicode `Cf`) go — U+FEFF, U+200B, U+200E, the soft hyphen —
  **except** a zero-width joiner that holds an emoji sequence together: dropping
  that one turns one family into four people;
- the text is normalised to NFC, so two spellings of one accented letter are one
  word and a search agrees with a sort;
- a small table of *typographic look-alikes* is mapped where it changes a word a
  reader would search for: the `fi` and `fl` ligatures. Quotes and dashes stay, and
  a printable character the faces lack is the typesetter's to fall back on.

Nothing here is recorded: a reader never sees a character that was never printed,
so there is no decision to explain (unlike a `BodyEdit`, which changes a word the
source wrote). A **printable** character the face lacks — U+21A9, a reply mark —
is not dropped here: the facts keep the source's character, and glyph coverage is
the typesetter's problem (`typeset`, lane C).
"""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Literal

#: The families a label or a plug belongs to; `facts.body` maps them to a `BodyEdit`.
type ChromeKind = Literal["link", "continue"]
type PromotionKind = Literal["promo", "links"]

#: The link labels a feed prints as a paragraph, and what each one proves.
#: `link` points elsewhere; `continue` says the body is not the whole article.
CHROME_LABELS: dict[str, ChromeKind] = {
    "comments": "link",
    "read full article": "continue",
    "read the full article": "continue",
    "read the full story": "continue",
    "continue reading": "continue",
    "read more": "continue",
}

#: What a label leaves on either side: an arrow, an ellipsis, a full stop.
_TRIM = " \t.…!»>→-"

#: A paragraph that opens with one of these is a call to action, not a paragraph.
PROMO_OPENERS: tuple[str, ...] = (
    "subscribe",
    "follow us",
    "follow me",
    "listen to",
    "watch our",
    "watch the full",
    "sign up",
    "download the app",
    "turn on notifications",
    "check out our",
    "support us",
)

#: A plug the description carries mid-sentence. Matched only in a line, never in prose.
PROMO_PHRASES: tuple[str, ...] = (
    "wherever you get your podcasts",
    "subscribe to",
    "our channel",
    "our newsletter",
    "follow us",
    "follow me",
    "turn on notifications",
    "daily digest",
    "sponsored by",
    "this video is sponsored",
)

#: An install line: the reader is told to put the publisher's own software on their device
#: (TASK-DK0463). It opens with the instruction, not with a sentence about one.
INSTALL_OPENERS: tuple[str, ...] = ("download ", "scan the qr", "get the ")

#: What an install line installs. "Download the report" is an article's instruction and
#: stays; a line is the page's own only when it names software the page ships.
APP_NOUN = re.compile(
    r"\b(?:apps?|android|ios|iphone|ipad|app store|google play|qr code|play store)\b",
    re.IGNORECASE,
)

#: An install line is a line, not a paragraph (measured: the longest on the open corpus is
#: 13 words; a paragraph about an app's launch is 50 and stays).
INSTALL_LINE_WORDS = 14

#: A promotion is a line, not a paragraph: this many words and it is prose (measured:
#: every prose paragraph on the corpus that mentions a podcast is over forty words).
PROMO_LINE_WORDS = 40

#: A paragraph whose words beside its addresses are at most this many is a bare link,
#: not a paragraph: the addresses carry the meaning and the labels only name them.
LINK_LABEL_WORDS = 6

#: An address, as a plugin's text carries it.
_URL = re.compile(r"https?://\S+")


#: The bytes no column and no face will take: C0 and C1 controls, less the two a
#: source may write as spacing.
_UNREADABLE = dict.fromkeys(
    [code for code in (*range(0x20), *range(0x7F, 0xA0)) if chr(code) not in "\t\n"], ""
)

#: A zero-width joiner, and the characters that make it an emoji sequence rather than a
#: stray format character. Anything at or above U+1F000 is a pictograph.
_ZWJ = 0x200D
_EMOJI_START = 0x1F000

#: Typographic look-alikes, mapped **only where needed**: the ligatures stand for the two
#: letters a reader would type, and a text search for "fi" must find them. Curly quotes and
#: dashes are *kept*: the paper's faces set them, they are the source's own typography, and
#: the owner's rule is that no other word changes. A character the faces lack is the
#: typesetter's problem, not this table's (U+21A9 is set from the wide fallback at one em,
#: `typeset.table.Cut.advance`).
_LOOK_ALIKE = str.maketrans({"\ufb01": "fi", "\ufb02": "fl"})


def decode(text: str) -> str:
    """The text a reader sees, with the source's HTML entities resolved."""
    return html.unescape(text)


def readable(text: str) -> str:
    """The text with nothing a column, a renderer or a face cannot take (design §3).

    Idempotent, and it changes no word: it drops what a browser would not draw, maps a
    typographic look-alike the faces lack, and folds the text to NFC.
    """
    if not text:
        return text
    folded = text.translate(_UNREADABLE)
    kept = "".join(
        char
        for index, char in enumerate(folded)
        if unicodedata.category(char) != "Cf" or _joins_emoji(folded, index)
    )
    return unicodedata.normalize("NFC", kept).translate(_LOOK_ALIKE)


def _joins_emoji(text: str, index: int) -> bool:
    """Whether the character at `index` is a joiner holding two pictographs together.

    The one format character the paper keeps is a zero-width joiner inside an emoji
    sequence: dropping it turns one family into four people. A lone one joins nothing,
    so it goes with the rest.
    """
    if ord(text[index]) != _ZWJ:
        return False
    before = ord(text[index - 1]) if index > 0 else 0
    after = ord(text[index + 1]) if index + 1 < len(text) else 0
    return before >= _EMOJI_START and after >= _EMOJI_START


def prose(text: str) -> str:
    """One source text as the paper may print it: entities decoded, then made readable.

    Both steps live here and the builder calls only this, so a new text field cannot
    pick up one and forget the other.
    """
    return readable(decode(text))


def chrome_kind(text: str) -> ChromeKind | None:
    """Whether a whole paragraph is a feed's link label, and what kind it is."""
    label = " ".join(text.split()).casefold().strip(_TRIM)
    return CHROME_LABELS.get(label)


def install_line(text: str) -> bool:
    """Whether a line tells the reader to install the publisher's app (TASK-DK0463).

    "Download the CNN App Politics 3 min read" is the page's own promotion with its section
    and read time welded behind it. Two facts together make it: an instruction at the head,
    and software in the line. "Download the report" stays — a report is not an install.
    """
    flat = " ".join(text.split())
    low = flat.casefold()
    if len(flat.split()) > INSTALL_LINE_WORDS:
        return False
    if not low.startswith(INSTALL_OPENERS):
        return False
    return APP_NOUN.search(low) is not None


def promotion_kind(text: str) -> PromotionKind | None:
    """Whether a paragraph is a publisher's promotion or a bare link, and which.

    `promo` is a call to action or a plug in a line; `links` is a paragraph that is
    only addresses and their labels. `None` is prose and stays.
    """
    flat = " ".join(text.split())
    low = flat.casefold()
    words = len(flat.split())
    if any(low.startswith(opener) for opener in PROMO_OPENERS):
        return "promo"
    if install_line(flat):
        return "promo"
    if words <= PROMO_LINE_WORDS and any(phrase in low for phrase in PROMO_PHRASES):
        return "promo"
    labels = len(_URL.sub(" ", flat).split())
    if labels <= LINK_LABEL_WORDS and _URL.search(flat) is not None:
        return "links"
    return None
