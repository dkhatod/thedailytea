"""The words of a block, every kind: one traversal, asked after the walk has finished.

Split out of `app.plugins.blocks`, which walks HTML and owns the block set. What counts as
a block's reading words is not a property of the walk: the walk is over by the time anything
asks, and three consumers ask the same question of the finished blocks — feed filtering
(`feedparse`), full-story word counting (`fullstory`) and the facts layer. So the traversal
lives here, next to the closed list of keys it reads, and `blocks.py` re-exports it:
`app.plugins.blocks.block_word_texts` is the name the plugin SDK and every caller already use
(`docs/plugins.md` §2).

A compound kind is one whose words live under a key of their own — a table's `header`, `rows`
and `cells` — and `_WORD_KEYS` is what makes the next one additive: a kind that puts its words
under one of these keys is read, counted and filtered by every consumer with no surgery in
them. Each word-string appears once: a table carries no `text` duplicate to double-count.
"""

from __future__ import annotations

from collections.abc import Iterator

#: The keys a block's reading words can live under, in the order a block reads them.
_WORD_KEYS = ("text", "items", "header", "rows", "cells", "caption")


def _texts_under(value: object) -> Iterator[str]:
    if isinstance(value, str):
        if value:
            yield value
    elif isinstance(value, list):
        for entry in value:
            yield from _texts_under(entry)
    elif isinstance(value, dict):
        for key in _WORD_KEYS:
            if key in value:
                yield from _texts_under(value[key])


def block_word_texts(block: dict[str, object]) -> list[str]:
    """Every reading word-string of one block, compound kinds included (see the module)."""
    texts: list[str] = []
    for key in _WORD_KEYS:
        if key in block:
            texts.extend(_texts_under(block[key]))
    return texts
