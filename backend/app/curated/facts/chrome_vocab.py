"""The one vocabulary of page controls and rails (lane Chrome4).

The UI verbs are a CLOSED class learned from the corpus measure in
`harness-local/agent-workflow/evidence/chrome3/score.py` (322 open-corpus items):
the right-hand side of a weld that convicts `"FollowFollow"` and spares `"iPhone"`.
This module states words only. `frame_signals` judges a fetched page's frame,
`body_chrome` judges a paragraph's furniture, and both read this one table.

The link-row table beside this module (`chrome_labels.json`) is the same idea in data: the
labels a page prints as controls, the separators that join them, and the extensions that
make a lone token an address. `row_span` applies it, and it is the one place a row's shape
is decided — `body_chrome.page_chrome` asks whether a paragraph carries one, and
`chrome_cut` asks where it ends so the writer's sentence survives the cut.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from app.curated.contracts.chrome_labels import ChromeLabels

#: The UI verbs the corpus teaches: the right-hand side of a widget weld. This is a
#: *class* of word a page's controls use, not one publisher's phrase list.
UI_VERBS = frozenset(
    [
        "expand",
        "close",
        "follow",
        "unfollow",
        "see",
        "show",
        "more",
        "less",
        "share",
        "link",
        "gift",
        "print",
        "save",
        "sign",
        "login",
        "logout",
        "subscribe",
        "menu",
        "search",
        "play",
        "watch",
        "listen",
        "hide",
        "dismiss",
        "open",
    ]
)

#: Generic control phrases every CMS's frame prints. Each is a page control, not a
#: sentence, and each was measured on the open corpus (The Verge's fetched pages).
UI_PHRASES: tuple[str, ...] = (
    "see all ",
    "see all",
    "part of",
    "follow topic",
    "follow topics",
    "follow this",
    "follow author",
    "posts from this",
    "will be added to your",
    "read more",
    "sign up",
    "log in",
    "most popular",
    "top stories",
    "our sites",
    "terms of use",
    "privacy policy",
    "cookie",
    "adchoices",
    "all rights reserved",
)

#: A rail's own title, printed dead centre above its shelf: the page's, never an article's
#: section head ("Related work" is the writer's; "Related" is the page's).
RAIL_TITLES = frozenset(
    {
        "related",
        "most popular",
        "top stories",
        "our sites",
        "recommended",
        "trending",
        "latest",
        "more",
        "editors' picks",
        "editor's picks",
    }
)

#: The prefixes that make a rail heading whatever follows them: "More in AI", "More in:
#: <story>", "More from the desk".
RAIL_PREFIXES = ("more in", "more from")

#: The stock phrases a feed prints around its article, already judged by `body_chrome`.
#: They live here so there is one vocabulary owner; this table is deliberately separate
#: from `UI_PHRASES`, which a fetched *page* prints as controls.
FEED_CHROME_PHRASES: tuple[str, ...] = (
    "skip to content",
    "skip to main content",
    "the homepage",
    "this is the title for the native ad",
    "will be added to your daily email digest",
    "follow topics and authors",
    "follow topics",
    "advertiser content from",
    "sign in to see your notifications",
    "manage preferences",
    "minimize to nav",
    "text settings",
    "loading comments",
)


#: The words a page puts before its link to the rest of the story, and that a summary the
#: page wrote ends with ("… Continue reading"). One list, two readers: `body_summary`
#: trims a trailing one from a brief, `pointer_line.pointer_line` convicts a paragraph that
#: is only one. It was declared in `body_summary` until the paragraph cut needed it.
POINTER_LABELS: tuple[str, ...] = (
    "continue reading",
    "read more",
    "read the full story",
    "read the full article",
    "read full article",
    "the full story",
)


@lru_cache(maxsize=1)
def load_labels() -> ChromeLabels:
    """The one file-backed link-row table, read once per process."""
    path = Path(__file__).with_name("chrome_labels.json")
    return ChromeLabels.model_validate_json(path.read_text(encoding="utf-8"))


#: The end of a sentence and the space after it: a row may begin there, never inside one.
_SENTENCE_GAP = re.compile(r"[.!?\u2026]+\s+")

#: A bare host, and a lone file name with a known extension: an address, not a sentence.
_HOST = re.compile(r"[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.[a-z]{2,12}")

#: The characters a row's part may wear around its label and still name it.
_TRIM = " \t.:;,()[]{}\"'"


def row_span(text: str, labels: ChromeLabels | None = None) -> tuple[int, int] | None:
    """Where the source's link row stands in `text`, or `None` when it carries none.

    A row is the page's own control bar or address, and it is never the reader's prose:

    - **an address** is the whole paragraph, one token (`docs/openapi.json`,
      `open-todo.app`). It is never cut out of a sentence, because a sentence that names an
      address is the writer's ("Every server describes its API at /api/v1/openapi.json") —
      that one reaches the paper as its own paragraph only when the page split it there;
    - **a control bar** is two to `max_labels` short parts joined by the table's separators,
      every part a known label (`Try the demo · Install · Docs · Website`). It stands at the
      paragraph's start or after a sentence's full stop, so a cut never opens mid-sentence.

    The span is a half-open `(start, end)` in the flattened paragraph, so the caller cuts
    the row and keeps the sentence that precedes it.
    """
    table = labels or load_labels()
    flat = " ".join(text.split())
    if not flat:
        return None
    if _address(flat, table):
        return (0, len(flat))
    starts = (0, *(match.end() for match in _SENTENCE_GAP.finditer(flat)))
    for start in starts:
        if _label_row(flat[start:], table):
            return (start, len(flat))
    return None


def _address(token: str, table: ChromeLabels) -> bool:
    """Whether the whole token is a path, a file name with a known extension, or a host.

    A **host** is printed in lower case (a page never sets `Open-todo.app`), so a mixed-case
    token with an unknown extension is a file name (`Jack.cab`), not an address: the paper
    keeps it, because the corpus says a listing of files is the writer's own material.
    """
    if " " in token or token.endswith((".", "!", "?")):
        return False
    tail = token.rsplit("/", 1)[-1]
    if "." in tail and tail.rsplit(".", 1)[-1].casefold() in table.path_extensions:
        return True
    return token == token.casefold() and _HOST.fullmatch(token) is not None


def _label_row(piece: str, table: ChromeLabels) -> bool:
    """Whether `piece` is only labels joined by separators: the page's control bar."""
    if len(piece) > table.max_row_chars:
        return False
    if any(mark in piece for mark in ".!?\u2026"):
        return False
    separators = "".join(re.escape(one) for one in table.separators)
    parts = [part for part in re.split(f"[{separators}]", piece) if part.strip()]
    if not 2 <= len(parts) <= table.max_labels:
        return False
    known = set(table.labels)
    for part in parts:
        if len(part.split()) > table.max_label_words:
            return False
        if " ".join(part.casefold().strip(_TRIM).split()) not in known:
            return False
    return True
