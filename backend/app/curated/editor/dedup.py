"""One story prints once, whatever the source did.

The owner saw one story twice on page 7 of the live day
(`live-2026-11-16-refetched-desks`): two AniList items, two ids, one title and one
two-episode summary, printed as two briefs. The corpus day carries the entry twice,
so every later pass sees two honest items and only the editor can tell they are one.

**The rule.** Two items from one source are one story when their `title_key` and their
stated summary are exactly equal; the reason that records the merge names the rule and the
item the paper kept. The title is the facts' own, which already lost its trims (`facts.titles`),
read through `contracts.titles.title_key` so a feed that states one headline twice - once with
the publication year, once with the author after a slash - is one fact and not two. The summary
is what a row prints: `brief`, else `deck`. No fuzzy matching: a near-duplicate is a different
story this round (design §5.1, emphasis not exclusion).

**Why the summary must be stated.** Merging is a deletion, and a deletion needs a
second fact besides the title: two real videos from one channel may share a title.
So an item whose source states no summary never merges — it cannot be shown to be
the same story. Measured on every captured day, this costs nothing: one duplicate
group, and it states a summary.

**The catalogue rule.** A stated catalogue record merges across sources on
`series_id + episode + of`, whatever account fetched it. The label file
`evidence/r11-labels/anilist_dupes.jsonl` names 29 such pairs; the corpus test checks every
labelled id, not a rule written to fit one pair.

**Why the kept one is the first in the pool.** The rundown prints inside a group in
the pool's order (`order.capped_rows`: "the pool's order, newest first"), so the
first item of a repeat is the first the reader would have met. Content and weight of
the two are equal by definition, so the page reads the same either way.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.titles import title_key
from app.curated.facts.franchise import canonical_id

#: The rule a merge is made by, named in the reason that records it. Two facts decide: the
#: title in its comparable form, and the summary the row prints. A reader who disagrees can
#: see both in the reason and widen or narrow the rule without touching the facts.
REPEAT_RULE = "title_key+summary"
#: An AniList catalogue record is named by its series id and episode, whatever account
#: fetched it. Two accounts sending one record are one item, not a story match.
CATALOG_RULE = "catalogue_record"
#: One event, two listings. An events aggregator sends the same night twice with different
#: seller words around it ("Disney's The Lion King" and "The Lion King at Lyceum Theatre -
#: London", one show in one room at one time), and the paper prints one listing a night.
EVENT_RULE = "event_title+start"

#: The words a listing's title carries that name the seller, not the show. They are dropped
#: from the COMPARISON only: the paper still prints the source's own words.
LISTING_NOISE: frozenset[str] = frozenset(
    {
        "tickets",
        "ticket",
        "london",
        "official",
        "vip",
        "experiences",
        "final",
        "live",
        "at",
        "in",
        "the",
        "a",
        "and",
        "of",
        "2026",
        "2027",
    }
)


def summary_of(item: ItemFacts) -> str | None:
    """The summary a row prints: the source's own line, else its deck."""
    written = item.brief or item.deck
    return written if written else None


def story_of(item: ItemFacts) -> tuple[str, str, str] | None:
    """What makes two items one story, or None when the paper cannot tell.

    `None` means one fact is missing, so the pair can never be called a repeat
    (the second-fact rule above). The title enters as `title_key`, so two spellings of one
    headline - a feed that keeps the publication year, a feed that puts the author after a
    slash - are the same fact (`contracts.titles`). The key is derived here and never written
    back to the facts: the paper still prints the source's own words.
    """
    written = summary_of(item)
    if written is None:
        return None
    return (item.source_id, title_key(item.title, byline=item.creator.name), written)


def catalog_key(item: ItemFacts) -> tuple[str, int | None, int | None] | None:
    """The canonical catalogue record, when the source states one.

    AniList derives `series_id` from `/anime/<media_id>`, so it names the record whatever
    account fetched it. `episode` and `of` separate records of the same series; both are
    absent on a catalogue note, where the series id alone names the record. The account
    (`source_id`) is deliberately not part of the key: two accounts seeing one record are
    a duplicate, not two stories.
    """
    if not item.series_id:
        return None
    # One stated PARENT edge names the franchise, so two language titles of one
    # show are one catalogue record ('anilist:218532' -> 'anilist:195516').
    key = canonical_id(item.series_id, item.relations)
    if key is None:
        return None
    return key, item.episode, item.of


def merge_rule(item: ItemFacts) -> str:
    """Which rule merged this item, for the reason the desk states."""
    if event_of(item) is not None:
        return EVENT_RULE
    return CATALOG_RULE if catalog_key(item) is not None else REPEAT_RULE


def event_of(item: ItemFacts) -> tuple[str, str] | None:
    """The night two listings both describe, or None when the paper cannot tell.

    A listing states its own start, so the instant is a hard fact: two listings at different
    times are different things to do, whatever they are called. The title enters as a set of
    its words with the seller's words and the venue's own words taken out, because one
    aggregator writes "Disney's The Lion King" where another writes "The Lion King at Lyceum
    Theatre - London". Both sides must state a start and a place: without a room, two shows of
    one name on one night cannot be shown to be one show.

    This is a comparison only. Nothing here is written back: the paper prints the words the
    source stated (`editor/dedup`, the second-fact rule).
    """
    if item.kind != "event" or item.when is None or not item.place:
        return None
    words = _listing_words(item.title) - _listing_words(item.place)
    if not words:
        return None
    return (" ".join(sorted(words)), item.when.at.isoformat())


def _listing_words(written: str) -> set[str]:
    """A listing's words for comparing two listings: lower case, no punctuation, no chrome.

    The possessive a seller puts first names the seller, not the show ("Disney's The Lion
    King" at the Lyceum and "The Lion King at Lyceum Theatre - London" are one night), so it
    is dropped before the words are set. Nothing here is printed.
    """
    # A source's own apostrophe may be the typographic one (U+2019): both name one word.
    words = written.replace("\u2019", "'").replace("\u2018", "'").split()
    if words and words[0].lower().endswith("'s"):
        words = words[1:]
    plain = " ".join(words).lower()
    bare = "".join(character if character.isalnum() else " " for character in plain)
    return {word for word in bare.split() if word not in LISTING_NOISE}


def without_repeats(pool: Sequence[ItemFacts]) -> tuple[list[ItemFacts], dict[str, str]]:
    """The pool with each story kept once, and which item each merged print became.

    Returns the first item of every repeat, in the pool's own order, and a map from
    each item the paper does not print to the one that stands for it. The merged item
    is not lost: its desk states the count, and the plan still accounts for it on the
    desk's "N more" line.
    """
    standing: dict[tuple[str | int | None, ...], str] = {}
    kept: list[ItemFacts] = []
    merged: dict[str, str] = {}
    for item in pool:
        record = catalog_key(item)
        key: tuple[str | int | None, ...] | None = ("catalog", *record) if record else None
        if key is None:
            story = story_of(item)
            if story is not None:
                key = ("repeat", *story)
        if key is None:
            night = event_of(item)
            if night is not None:
                key = ("event", *night)
        if key is None:
            kept.append(item)
            continue
        first = standing.get(key)
        if first is None:
            standing[key] = item.item_id
            kept.append(item)
            continue
        merged[item.item_id] = first
    return kept, merged
