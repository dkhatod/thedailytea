"""One story prints once, whatever the source did.

The owner saw one story twice on page 7 of the live day
(`live-2026-11-16-refetched-desks`): two AniList items, two ids, one title and one
two-episode summary, printed as two briefs. The corpus day carries the entry twice,
so every later pass sees two honest items and only the editor can tell they are one.

**The rule.** Two items from one source are one story when their `title_key` and their
stated summary are exactly equal; the reason that records the merge names the rule and the
item the paper kept. The title is the facts' own, which already lost its trims (`facts.titles`),
read through `contracts.title_key.title_key` so a feed that states one headline twice - once with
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
from urllib.parse import urlsplit

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.title_key import title_key
from app.curated.facts.franchise import canonical_id

#: The rule a merge is made by, named in the reason that records it. Two facts decide: the
#: title in its comparable form, and the summary the row prints. A reader who disagrees can
#: see both in the reason and widen or narrow the rule without touching the facts.
REPEAT_RULE = "title_key+summary"
#: One source states one headline twice under two addresses and summaries.
TITLE_RULE = "title_key+source"
#: Two sources can state the same story address and comparable title.
ADDRESS_RULE = "url+title_key"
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
    slash - are the same fact (`contracts.title_key`). The key is derived here and never written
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


def title_of(item: ItemFacts) -> tuple[str, str] | None:
    """A source's own headline identifies one story across its wrapper summaries.

    Only a feed wrapper ("From The Globe and Mail.") is a summary that carries no story
    detail; two stated summaries that differ still name two stories (design §5.1).
    """
    summary = summary_of(item)
    if summary is None or not summary.startswith("From "):
        return None
    title = title_key(item.title, byline=item.creator.name)
    return (item.source_id, title) if title else None


def address_of(item: ItemFacts) -> tuple[str, str] | None:
    """A stated web address and title identify a story across source accounts."""
    if not item.url:
        return None
    try:
        parsed = urlsplit(item.url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return None
    except ValueError:
        return None
    title = title_key(item.title, byline=item.creator.name)
    return (item.url, title) if title else None


def merge_rule(item: ItemFacts, witnesses: Sequence[ItemFacts]) -> str:
    """Name the fact shared with a member of the kept item's identity group."""
    for rule, fact in (
        (CATALOG_RULE, catalog_key),
        (REPEAT_RULE, story_of),
        (TITLE_RULE, title_of),
        (EVENT_RULE, event_of),
        (ADDRESS_RULE, address_of),
    ):
        key = fact(item)
        if key is not None and any(
            other.item_id != item.item_id and key == fact(other) for other in witnesses
        ):
            return rule
    raise ValueError("merged items do not share a stated identity")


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
    standing: dict[tuple[str | int | None, ...], int] = {}
    parent = list(range(len(pool)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for index, item in enumerate(pool):
        for name, fact in (
            ("catalog", catalog_key),
            ("repeat", story_of),
            ("title", title_of),
            ("event", event_of),
            ("address", address_of),
        ):
            value = fact(item)
            if value is None:
                continue
            key = (name, *value)
            previous = standing.setdefault(key, index)
            left, right = root(index), root(previous)
            parent[max(left, right)] = min(left, right)

    kept: list[ItemFacts] = []
    merged: dict[str, str] = {}
    for index, item in enumerate(pool):
        first = root(index)
        if first == index:
            kept.append(item)
        else:
            merged[item.item_id] = pool[first].item_id
    return kept, merged
