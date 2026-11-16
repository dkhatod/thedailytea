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
"""

from __future__ import annotations

import html

#: The link labels a feed prints as a paragraph, and what each one proves.
#: `link` points elsewhere; `continue` says the body is not the whole article.
CHROME_LABELS: dict[str, str] = {
    "comments": "link",
    "read full article": "continue",
    "read the full article": "continue",
    "read the full story": "continue",
    "continue reading": "continue",
    "read more": "continue",
}

#: What a label leaves on either side: an arrow, an ellipsis, a full stop.
_TRIM = " \t.…!»>→-"


def decode(text: str) -> str:
    """The text a reader sees, with the source's HTML entities resolved."""
    return html.unescape(text)


def chrome_kind(text: str) -> str | None:
    """Whether a whole paragraph is a feed's link label, and what kind it is."""
    label = " ".join(text.split()).casefold().strip(_TRIM)
    return CHROME_LABELS.get(label)
