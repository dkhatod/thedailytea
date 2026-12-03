"""The five signals of design §7.2, one function each, and the sentence each one owes.

Every signal answers two questions: how much is this worth, and what may the paper
say about it. The answer to the second is a `Reason` `{kind, code, params}`, and
the codes are not chosen here: `styles/magazine/words.json` already holds a
sentence for each one and the values it prints —

| code | the style prints |
|---|---|
| `favourite` | "You marked {who} as a favourite." |
| `continuity` | "The next part of {series}, which you follow. The paper printed
  part {prev} on {prev_date}." |
| `rarity` | "{who} publishes about {every}. This is new." |
| `freshness` | "Published {when}." |
| `fit` | "It takes {minutes} minutes, and this sitting has room." |
| `preview` | "{minutes} minutes of unbroken text. This sitting prints the opening." |

So a signal may emit no code the style cannot print, and no value the style has no
slot for. A signal that cannot state its fact honestly emits nothing and is worth
nothing: rarity without a measured cadence would print an invented sentence, which
design §3 makes an anti-goal.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import date
from itertools import pairwise

from app.curated.contracts.bid_terms import BidTerm
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts

from .constants import (
    FRESHNESS_DAYS,
    FRESHNESS_STEP,
    RARITY_BANDS,
    RARITY_SLOWEST,
)
from .types import Edition


def score(
    item: ItemFacts,
    edition: Edition,
    *,
    remaining: int,
    bids: Sequence[BidTerm],
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, list[Reason]]:
    """What this item is worth, and every reason the paper may print for it.

    `bids` is the style's priced terms, in the style's order: each row names one measured
    capability and what it is worth today. The measurement is code; the price is data.
    `cadence`, when given, is the table the edit already measured from its pool
    (ADR-0108). Without one, rarity measures the pool for that call; the edit
    boundary passes the table so this never happens once per candidate.
    """
    found: list[Reason] = []
    total = 0
    for term in bids:
        measured = MEASURES[term.measure](item, edition, remaining, term, cadence)
        points, reason = measured
        total += points
        if reason is not None:
            found.append(reason)
    return total, found


def favourite(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """A creator or a series the reader marked (design §6.4)."""
    del remaining, cadence
    marks = edition.favourites
    if item.creator.creator_id in marks.creator_ids:
        return term.weight, _signal("favourite", who=item.creator.name)
    if item.series_id is not None and item.series_id in marks.series_ids:
        return term.weight, _signal("favourite", who=item.series or item.series_id)
    return 0, None


def continuity(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """The next part of a series the reader follows, when the paper printed one before."""
    del remaining, cadence
    if item.series_id is None or item.episode is None:
        return 0, None
    if item.series_id not in edition.favourites.series_ids:
        return 0, None
    printed = edition.history.series_printed.get(item.series_id)
    if printed is None or printed.episode >= item.episode:
        return 0, None
    return term.weight, _signal(
        "continuity",
        series=item.series or item.series_id,
        prev=printed.episode,
        prev_date=printed_date(printed.date),
    )


def rarity(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """A source that rarely publishes, when the paper has measured how rarely.

    The cadence is a measured number, never a guess (design §3). The day's own pool
    states it from the dates its items carry (ADR-0088 a10 §6d), and the paper's
    memory overrides it once it has a longer record (ADR-0096) — the same signal and
    the same reason code either way. A source with fewer than two publication days
    states no interval, so the signal is silent rather than inventing one.
    """
    del remaining
    remembered = edition.history.source_cadence.get(item.source_id)
    if remembered is not None:
        days = remembered
    else:
        table = cadence if cadence is not None else pool_cadence(edition.pool)
        days = table.get(item.source_id)
    if days is None:
        return 0, None
    return term.weight, _signal(
        "rarity", who=item.outlet or item.creator.name, every=cadence_words(days)
    )


def pool_cadence(pool: Sequence[ItemFacts]) -> dict[str, int]:
    """Each source's publishing cadence, in days, from the dates already in the pool.

    The cadence is the **median interval between the distinct days** a source
    published in the pool (ADR-0088 a10 §6d). Distinct days, because twelve posts on
    one day measure no interval between days; an even number of intervals takes the
    upper of the two middle ones, so the stated cadence is always a real interval
    rather than an invented average. A source with one day, or none, states nothing
    and is absent from the answer.
    """
    days: dict[str, list[date]] = {}
    for item in pool:
        if item.when is None:
            continue
        days.setdefault(item.source_id, []).append(item.when.at.date())
    cadence: dict[str, int] = {}
    for source_id, published in days.items():
        unique = sorted(set(published))
        if len(unique) < 2:
            continue
        gaps = sorted((later - earlier).days for earlier, later in pairwise(unique))
        cadence[source_id] = gaps[len(gaps) // 2]
    return cadence


def freshness(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """Newer before older. The reason prints the paper's own word for the day."""
    del remaining, cadence
    age = age_days(item, edition.date)
    if age is None:
        return 0, None
    points = term.weight - FRESHNESS_STEP * age
    if points <= 0 or age >= FRESHNESS_DAYS:
        return 0, None
    return points, _signal("freshness", when=day_words(item.when.at.date(), edition.date))  # type: ignore[union-attr]


def fit(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """A length that suits the room left in the sitting.

    The floor reason: a feature the sitting has room for can always say so, which
    is what keeps "every feature has a reason" true when nothing else fires.
    """
    del edition, cadence
    if item.length is None or item.length.unit != "read":
        return 0, None
    if item.length.value > remaining:
        return 0, None
    return term.weight, _signal("fit", minutes=item.length.value)


def art(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """A picture a measured matte can cut, so the page can set a figure instead of a rectangle.

    The offer is the decoder's own (`PictureFacts.cutout`), never a guess about the picture: an
    item with no measured matte bids nothing and prints plainly, which is the honest default.
    The price is the style's row, so what art is worth today is data.
    """
    del edition, remaining, cadence
    cutout = item.picture.facts.cutout if item.picture is not None else None
    if cutout is None or not cutout.holds_px:
        return 0, None
    return term.weight, _signal("art", px=cutout.holds_px, kind=cutout.kind)


def breadth(
    item: ItemFacts,
    edition: Edition,
    remaining: int,
    term: BidTerm,
    cadence: Mapping[str, int] | None = None,
) -> tuple[int, Reason | None]:
    """How many newsrooms state this story: the first signal the paper has that is not a picture.

    The source states it (`facts.coverage`, ADR-0134 §1.4): Google News files a cluster with the
    publishers that also ran it. The term is `min(sqrt(outlets), cap)` scaled to the row's price, so
    the second newsroom is worth more than the tenth and no story earns more than `cap`. `cap` is
    the row's, not a constant here: a designer who wants wire dominance to matter states a bigger
    one, and the reason prints both the count and the ceiling it was measured against.

    A story that states no coverage bids nothing. ADR-0123's defect — thirteen items about one
    company printing as thirteen unrelated stories — is what this term exists to price, and a day
    where the source says nothing is a day the editor's own weight must carry.
    """
    del edition, remaining, cadence
    stated = item.coverage
    if stated is None or not stated.outlets:
        return 0, None
    outlets = len(stated.outlets)
    cap = float(term.cap or outlets)
    term_value = min(math.sqrt(outlets), cap)
    points = round(term.weight * term_value / cap)
    # The reason prints the count and the ceiling it was measured against, as the style's sentence
    # prints them: a param is a value a reader checks, never a float with a binary tail.
    return points, _signal(
        "breadth", outlets=outlets, term=f"{term_value:.1f}", cap=f"{cap:.1f}"
    )


#: The measured capabilities a bid term may price, by the name a row states. A capability
#: is a measurement (code); what it is worth today is a row (data), and the row's own shape
#: (`cap`, and any field a measure reads) travels with it so a price is never half in Python.
MEASURES = {
    "art": art,
    "favourite": favourite,
    "continuity": continuity,
    "rarity": rarity,
    "freshness": freshness,
    "fit": fit,
    "breadth": breadth,
}


def age_days(item: ItemFacts, today: date) -> int | None:
    """How many days ago the paper's day the item was published, or `None`."""
    if item.when is None:
        return None
    return (today - item.when.at.date()).days


def day_words(day: date, today: date) -> str:
    """The word the paper prints for a day: never a countdown (page kit §4)."""
    age = (today - day).days
    if age <= 0:
        return "out today"
    if age == 1:
        return "yesterday"
    if age < 7:
        return day.strftime("%A")
    return f"on {day.day} {day.strftime('%B')}"


def printed_date(day: date) -> str:
    """A date as the paper prints it beside a part it printed before: `Friday 6 November`."""
    return f"{day.strftime('%A')} {day.day} {day.strftime('%B')}"


def cadence_words(days: int) -> str:
    """A measured publishing cadence in the words the rarity sentence prints."""
    for limit, words in RARITY_BANDS:
        if days <= limit:
            return words
    return RARITY_SLOWEST


def _signal(code: str, **params: str | int) -> Reason:
    """One structured reason: a code the style has a sentence for, and its values."""
    return Reason(kind="signal", code=code, params=dict(params))
