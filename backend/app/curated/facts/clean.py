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
(`harness-local/agent-workflow/evidence/manager-review-real-2.md`, item 2). Two
shapes make a paragraph a promotion, because one is not enough: the paragraph
**opens with a call to action** ("Subscribe to our channel…", "Watch the full
episode…"), or it carries a **plug phrase** ("wherever you get your podcasts") and
is a line rather than prose, under `PROMO_LINE_WORDS`. The length guard is what
keeps a real paragraph: a 66-word paragraph about a guest who hosts a podcast is
the article, and it stays. Measured on the corpus: 33 paragraphs match, of which
the prose ones are all over 40 words.

A third shape leaves nothing to print: a paragraph that is **mostly a bare link**
— under `LINK_LABEL_WORDS` words beside its addresses — is a way out of the
article, not a paragraph of it.
"""

from __future__ import annotations

import html
import re
from typing import Literal
from urllib.parse import urlsplit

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
    "sponsored by",
    "this video is sponsored",
)

#: A promotion is a line, not a paragraph: this many words and it is prose (measured:
#: every prose paragraph on the corpus that mentions a podcast is over forty words).
PROMO_LINE_WORDS = 40

#: A paragraph whose words beside its addresses are at most this many is a bare link,
#: not a paragraph: the addresses carry the meaning and the labels only name them.
LINK_LABEL_WORDS = 6

#: An address, as a plugin's text carries it.
_URL = re.compile(r"https?://\S+")


def decode(text: str) -> str:
    """The text a reader sees, with the source's HTML entities resolved."""
    return html.unescape(text)


def chrome_kind(text: str) -> ChromeKind | None:
    """Whether a whole paragraph is a feed's link label, and what kind it is."""
    label = " ".join(text.split()).casefold().strip(_TRIM)
    return CHROME_LABELS.get(label)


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
    if words <= PROMO_LINE_WORDS and any(phrase in low for phrase in PROMO_PHRASES):
        return "promo"
    labels = len(_URL.sub(" ", flat).split())
    if labels <= LINK_LABEL_WORDS and _URL.search(flat) is not None:
        return "links"
    return None


def same_picture(one: str, other: str) -> bool:
    """Whether two addresses name the same file, which is what makes a picture a repeat.

    A source resizes one photograph by rewriting its query string, so `?width=240`
    and `?width=800` are one picture twice (`urllib.parse`, design §5.2).
    """
    return urlsplit(one).path == urlsplit(other).path and urlsplit(one).netloc == urlsplit(
        other
    ).netloc
