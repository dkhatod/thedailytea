"""The one vocabulary of page controls and rails (lane Chrome4).

The UI verbs are a CLOSED class learned from the corpus measure in
`harness-local/agent-workflow/evidence/chrome3/score.py` (322 open-corpus items):
the right-hand side of a weld that convicts `"FollowFollow"` and spares `"iPhone"`.
This module states words only. `frame_signals` judges a fetched page's frame,
`body_chrome` judges a paragraph's furniture, and both read this one table.
"""

from __future__ import annotations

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
