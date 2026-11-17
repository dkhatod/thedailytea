"""One story prints once, whatever the source did.

The owner saw one story twice on page 7 of the live day
(`live-2026-11-16-refetched-desks`): two AniList items, two ids, one title and one
two-episode summary, printed as two briefs. The corpus day carries the entry twice,
so every later pass sees two honest items and only the editor can tell they are one.

**The rule.** Two items from the same source are one story when their cleaned
`title` and their stated summary are exactly equal. The title is the facts' own,
which already lost its trims (`facts.titles`), and the summary is what a row prints:
`brief`, else `deck`. No fuzzy matching: a near-duplicate is a different story this
round (design §5.1, emphasis not exclusion).

**Why the summary must be stated.** Merging is a deletion, and a deletion needs a
second fact besides the title: two real videos from one channel may share a title.
So an item whose source states no summary never merges — it cannot be shown to be
the same story. Measured on every captured day, this costs nothing: one duplicate
group, and it states a summary.

**Why the kept one is the first in the pool.** The rundown prints inside a group in
the pool's order (`order.capped_rows`: "the pool's order, newest first"), so the
first item of a repeat is the first the reader would have met. Content and weight of
the two are equal by definition, so the page reads the same either way.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import ItemFacts


def summary_of(item: ItemFacts) -> str | None:
    """The summary a row prints: the source's own line, else its deck."""
    written = item.brief or item.deck
    return written if written else None


def story_of(item: ItemFacts) -> tuple[str, str, str] | None:
    """What makes two items one story, or None when the paper cannot tell.

    `None` means one fact is missing, so the pair can never be called a repeat
    (the second-fact rule above).
    """
    written = summary_of(item)
    if written is None:
        return None
    return (item.source_id, item.title, written)


def without_repeats(pool: Sequence[ItemFacts]) -> tuple[list[ItemFacts], dict[str, str]]:
    """The pool with each story kept once, and which item each merged print became.

    Returns the first item of every repeat, in the pool's own order, and a map from
    each item the paper does not print to the one that stands for it. The merged item
    is not lost: its desk states the count, and the plan still accounts for it on the
    desk's "N more" line.
    """
    standing: dict[tuple[str, str, str], str] = {}
    kept: list[ItemFacts] = []
    merged: dict[str, str] = {}
    for item in pool:
        story = story_of(item)
        if story is None:
            kept.append(item)
            continue
        first = standing.get(story)
        if first is None:
            standing[story] = item.item_id
            kept.append(item)
            continue
        merged[item.item_id] = first
    return kept, merged
