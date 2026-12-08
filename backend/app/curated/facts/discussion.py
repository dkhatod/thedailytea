"""Where the article ends and the page's discussion begins (finding `body.comments_cut`).

A page prints its comments after the story, and the ingest keeps them: on live 2026-11-16 the
Thinkpad lead's body holds 761 blocks, the article's ten and then "321 Comments", a run of
"Name on <date>" headers with a paragraph each, and the page's "Responses / On Bluesky" tail.
The paper printed 745 of them on pages 6-7 (`RULING-NEWS` follow-up, the gate's finding).

The end of the article is a structure, not a phrase list, so three shapes state it and nothing
names a source:

- **a count** — a heading or short block that is a number and the word for a reply ("321
  Comments", "48 responses"): the page is telling the reader how many follow, so they follow;
- **a discussion heading** — "Comments", "Responses", "Leave a Reply" as the block's whole
  words, when the blocks under it read as a discussion (a comment header or a run of three);
- **the run that follows either** — cut to the end of the body, because a page prints its
  discussion last and its own footer after it.

A story *about* comments keeps its words: the marker must stand after `MIN_ARTICLE_BLOCKS`
blocks of article, so a body that opens with "Comments" is not a discussion.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BodyBlock

#: The article has to stand before a discussion marker can close it.
MIN_ARTICLE_BLOCKS = 3

#: The fewest blocks under a bare discussion heading for it to be a discussion.
MIN_DISCUSSION_BLOCKS = 3

#: A page counting its replies: a number and the word for one, and nothing else in the block.
COMMENT_COUNT = re.compile(
    r"^\s*\d[\d,]*\s*(?:comments?|responses?|replies|remarks?|reactions?)\s*$", re.IGNORECASE
)

#: The labels a page prints alone above its discussion.
DISCUSSION_LABELS = frozenset(
    {
        "comments",
        "comment",
        "responses",
        "response",
        "replies",
        "leave a reply",
        "leave a comment",
        "join the discussion",
        "reader comments",
        "discussion",
    }
)

#: A comment's own header: a name and the day it was written, or a name and its verb.
COMMENT_HEADER = re.compile(
    r"(?:\b(?:on|wrote on|posted on)\s+"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b)"
    r"|(?:\b(?:says|wrote|said)\s*:?\s*$)",
    re.IGNORECASE,
)


def without_discussion(blocks: Sequence[BodyBlock]) -> tuple[list[BodyBlock], Reason | None]:
    """The article's blocks, and the finding that the page's discussion was cut."""
    start = discussion_start(blocks)
    if start is None:
        return list(blocks), None
    return list(blocks[:start]), Reason(
        kind="body", code="comments_cut", params={"blocks": len(blocks) - start}
    )


def discussion_start(blocks: Sequence[BodyBlock]) -> int | None:
    """The block where the page's discussion begins, or `None` when the body holds none."""
    for index, block in enumerate(blocks):
        if index < MIN_ARTICLE_BLOCKS:
            continue
        text = _text(block)
        if not text:
            continue
        after = blocks[index + 1 :]
        if COMMENT_COUNT.match(text):
            return index
        if text.casefold() in DISCUSSION_LABELS:
            if sum(1 for one in after if COMMENT_HEADER.search(_text(one))) >= 1:
                return index
            if len(after) >= MIN_DISCUSSION_BLOCKS:
                return index
    return None


def _text(block: BodyBlock) -> str:
    """A block's own words, whole-word spacing kept."""
    return " ".join((block.text or " ".join(block.items)).split())
