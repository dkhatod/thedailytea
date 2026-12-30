"""The form two titles share when they are one story.

A source does not state one headline the same way twice. One feed keeps the year the piece was
first published ("... Back to Life (2007)"); another puts the author after a slash
("... Back to Life / sammatilda"); an article's own body opens with the H1 the title was cut
from. The editor compares titles to decide that two items are one story (`editor.dedup`), and
the pour compares an item's title with the body heading under it (`flow.column_items`).
Both need the same form, and neither may import the other (the import contracts in
`pyproject.toml`), so the form lives here, beside the contracts both already read.

**The rule is the facts' own** (`facts.titles`): a title loses only what the record itself
states around the headline — a trailing year in parentheses, which is no word of the headline,
and a trailing "/ Author" whose name is the item's own creator. Case and whitespace fold.
Every word of the headline stays, so two different stories stay different: a caller still needs
a second fact before it deletes anything — `editor.dedup`'s stated summary, `flow.column_items`'s
same item.

**Why this is not a title edit.** `facts.titles` rewrites the title the reader reads and records
a `TitleEdit`; here nothing is rewritten. The key is derived at comparison time, so the paper
still prints the source's own words and a caller can always widen or narrow the comparison
without touching the facts.
"""

from __future__ import annotations

import re
import unicodedata

#: A trailing year in parentheses or brackets: when the piece was first published. It is the
#: only parenthetical removed, because a feed that keeps a publication year is the measurement.
_YEAR = re.compile(r"\s*[(\[](?:19|20)\d{2}[)\]]\s*$")

#: A trailing byline: a slash, then one short run with no slash, full stop or comma in it. The
#: capture is the name, so the caller can compare it with the name the record states.
_BYLINE = re.compile(r"\s+/\s+([^/,.;:!?]{1,60})$")


def title_key(title: str, *, byline: str | None = None) -> str:
    """The form of `title` that two spellings of one story share.

    `byline` is the name the record itself states for the author (an item's creator). A
    trailing "/ Name" is removed only when it is that name, so a headline that happens to
    carry a slash keeps both of its halves. With no `byline` stated, only the year goes.
    """
    text = " ".join(unicodedata.normalize("NFKC", title).casefold().split())
    while True:
        trimmed = _YEAR.sub("", text)
        match = _BYLINE.search(trimmed)
        if match is not None and byline and _letters(match.group(1)) == _letters(byline):
            trimmed = trimmed[: match.start()]
        if trimmed == text:
            return text
        text = trimmed


def display_title(title: str) -> str:
    """The title as the paper prints it, never ending on a word the record cut in two.

    A feed may store a title truncated at its own limit (the 30 Dec lead ended on an opening
    quote and a cut word). An opening quote on the final word with no closer is that cut, so
    the partial token is replaced by an ellipsis and every complete word before it stays.
    """
    text = " ".join(title.split())
    if not text:
        return text
    tokens = text.split(" ")
    last = tokens[-1]
    if (
        len(last) > 1
        and last[0] in "\u2018\u201c([\u00ab"
        and not any(closer in last[1:] for closer in "\u2019\u201d)]\u00bb")
    ):
        tokens[-1] = "…"
        return " ".join(tokens)
    return text


def _letters(text: str) -> str:
    """A name's letters and digits only, so one spelling of a name matches another."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return "".join(char for char in folded if char.isalnum())
