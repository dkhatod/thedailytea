"""A run of short list-like paragraphs the page split off, back as one list.

A fetched page that loses its `<ul>` prints each item as its own paragraph ("1", "2",
"18", "#hermitcraft #etho #minecraft"), and a column of one-word paragraphs is not the
article: it is a list the block set can print properly (`residue.txt`, DK0402). Two or
more consecutive marked or very short paragraphs become one list block; the words are
kept, their order is kept, and the marker is dropped because the list states it.
"""

from __future__ import annotations

import re

from app.curated.contracts.facts import BodyBlock

from .body_chrome import SENTENCE_END, rundown_line
from .words import block_words

JOINED_ITEM_WORDS = 4

_LIST_MARKER = re.compile(r"^\s*(?:[-*\u2022\u00b7]|\(?\d{1,2}[.)])\s+")


def joined_list(blocks: list[BodyBlock]) -> list[BodyBlock]:
    """A run of list items the page split into paragraphs, back as one list."""
    out: list[BodyBlock] = []
    run: list[tuple[str, int | None]] = []
    for block in [*blocks, None]:
        item = _list_item(block) if block is not None else None
        if block is not None and item is not None:
            run.append((item, block.source_index))
            continue
        if len(run) >= 2:
            out.append(
                BodyBlock(
                    kind="list",
                    items=[text for text, _ in run],
                    words=sum(block_words("paragraph", text, []) for text, _ in run),
                    source_index=run[0][1],
                )
            )
        elif run:
            text, source_index = run[0]
            out.append(
                BodyBlock(
                    kind="paragraph",
                    text=text,
                    words=block_words("paragraph", text, []),
                    source_index=source_index,
                )
            )
        run = []
        if block is not None:
            out.append(block)
    return out


def _list_item(block: BodyBlock) -> str | None:
    """The item a paragraph carries, when that paragraph is a list item on its own."""
    if block.kind != "paragraph" or not block.text.strip():
        return None
    marked = _LIST_MARKER.match(block.text)
    if marked is not None:
        return block.text[marked.end() :].strip() or None
    if rundown_line(block.text):
        return block.text.strip()
    words = block.text.split()
    if len(words) <= JOINED_ITEM_WORDS and not block.text.rstrip().endswith(SENTENCE_END):
        return block.text.strip()
    return None
