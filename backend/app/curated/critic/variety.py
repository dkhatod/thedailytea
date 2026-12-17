"""How different one edition is from another, measured from the page plans alone.

The critic proves an edition is right (`rules.py`) and what a bad page costs
(`badness.py`). Neither can say the thing the owner asked for: that today's paper is not
yesterday's paper (design §2, "recurring formats", "a different edition daily"). This
module answers only that: `signature` states what an edition *looks like* as data, and
`distance` is one number for how far apart two signatures are. No text, no images, no
style — only the plan the reader draws.

**The signature** holds five facts of a plan:

- `cover`: the first page's lead kind (the role its lead block prints the headline with,
  or `none`), whether page 1 draws a picture, and the block ids page 1 carries in
  document order. A block id is its group id with any per-item index or uuid dropped
  (`body:3` → `body`, `pairing:<uuid>` → `pairing`), so two days' blocks compare equal.
- `page_labels`: one label per page, `role` when the page states no section and
  `role:section` when it does. This is the edition's arc: cover, then which pages, in
  which order.
- `blocks`: the histogram of the same block-id stems over every page's primitives and
  block references — how much of each kind of block the edition prints.
- `page_count`: how long it is.
- `picture_share`: the share of pages that carry at least one picture.

**The distance** is the mean of five parts, each in `[0, 1]`, so a distance is in
`[0, 1]`: `0` for an edition against itself, `1` only when every part is fully apart.
`parts` states them by name, so a report can say *which* part moved.

- `cover`: the share of the cover's three facts that differ (0, 1/3, 2/3 or 1).
- `structure`: the Levenshtein distance between the two `page_labels` sequences, over
  the longer sequence's length. Order matters; a renamed section moves it.
- `blocks`: half the L1 distance between the two blocks' normalised histograms (0.
  half, because two distributions each summing to 1 are at most 2 apart).
- `pages`: `|a - b| / max(a, b)` page counts.
- `pictures`: the difference between the two picture shares.

The five parts are weighted equally on purpose: a cover, an arc, a mix of blocks, a
length and a picture share are five things a reader would notice, and no owner has
ruled that one matters more. A weight is a style setting's job if it ever becomes one.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan

#: The roles a cover's lead block prints its headline with. A `title` is a lead given a
#: long read; a `heading` is the same item in a rundown's clothes.
LEAD_ROLES = ("title", "heading")

#: A block id's per-item tail: a numeric block index, or a uuid the composer appends.
_INDEX = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-", re.IGNORECASE)


@dataclass(frozen=True)
class CoverShape:
    """What page 1 states about today's edition in three facts."""

    lead_kind: str
    picture: bool
    blocks: tuple[str, ...]


@dataclass(frozen=True)
class Signature:
    """One edition, as the five facts a variety measure compares."""

    edition_id: str
    cover: CoverShape
    page_labels: tuple[str, ...]
    blocks: tuple[tuple[str, int], ...]
    page_count: int
    picture_share: float


def signature(plan: PagePlan) -> Signature:
    """State the five facts of one page plan."""
    cover = plan.pages[0]
    return Signature(
        edition_id=plan.edition_id,
        cover=_cover_shape(cover),
        page_labels=tuple(_label(page) for page in plan.pages),
        blocks=tuple(sorted(_histogram(plan).items())),
        page_count=len(plan.pages),
        picture_share=_picture_share(plan),
    )


def parts(first: Signature, second: Signature) -> dict[str, float]:
    """The five parts of the distance, each `0..1`, by the name the docstring gives it."""
    return {
        "cover": _cover_distance(first.cover, second.cover),
        "structure": _sequence_distance(first.page_labels, second.page_labels),
        "blocks": _histogram_distance(dict(first.blocks), dict(second.blocks)),
        "pages": _ratio_distance(first.page_count, second.page_count),
        "pictures": abs(first.picture_share - second.picture_share),
    }


def distance(first: Signature, second: Signature) -> float:
    """How far apart two editions are: the mean of the five parts, in `0..1`."""
    values = parts(first, second).values()
    return sum(values) / len(values)


def reason(first: PagePlan, second: PagePlan) -> Reason:
    """State how far apart two editions' page shapes are, as the colophon's reason.

    Stated, never failing: `critic.variety_distance` is the reading `critic/readings.py`
    puts in the report beside the edition it describes, with the parts as a readable list
    because a reason's params are scalars, never a nested object.
    """
    one, two = signature(first), signature(second)
    moved = parts(one, two)
    return Reason(
        kind="critic",
        code="critic.variety_distance",
        params={
            "distance": round(distance(one, two), 3),
            "parts": ",".join(f"{name}={value:.2f}" for name, value in moved.items()),
        },
    )


def matrix(
    signatures: Sequence[Signature],
) -> tuple[tuple[str, ...], tuple[tuple[float, ...], ...]]:
    """The names and the full distance matrix, for a table: zero on the diagonal.

    Symmetric by construction, because every part is a distance between two values.
    """
    names = tuple(one.edition_id for one in signatures)
    return names, tuple(
        tuple(distance(first, second) for second in signatures) for first in signatures
    )


# --- one fact of an edition at a time --------------------------------------------------


def _stem(group_id: str) -> str:
    """A block id without its per-item tail: `body:3` is `body`, a uuid's group is its name."""
    head, _, rest = group_id.partition(":")
    if not rest:
        return head
    if rest.isdigit() or _INDEX.match(rest):
        return head
    return f"{head}:{rest}"


def _label(page: Page) -> str:
    """A page's place in the arc: its role, and its section when it states one."""
    return f"{page.role}:{page.section}" if page.section else page.role


def _cover_shape(cover: Page) -> CoverShape:
    """The cover's lead kind, whether it draws a picture, and the blocks it carries.

    The lead kind is the role the first cover block prints its headline with: a `title`
    for a lead with a long read, a `heading` for a rundown cover's first row, and `none`
    for a cover that leads with nothing (an edition with no features at all).
    """
    blocks = tuple(dict.fromkeys(_stem(one.group_id) for one in cover.primitives if one.group_id))
    lead = next((block for block in blocks if block.startswith("cover:")), None)
    lead_kind = "none"
    if lead is not None:
        lead_kind = next(
            (
                one.role
                for one in cover.primitives
                if one.group_id is not None
                and _stem(one.group_id) == lead
                and one.role in LEAD_ROLES
            ),
            "none",
        )
    return CoverShape(
        lead_kind=lead_kind,
        picture=any(one.type == "picture" for one in cover.primitives),
        blocks=blocks,
    )


def _histogram(plan: PagePlan) -> Counter[str]:
    """Every block the edition's pages carry, by stem: its primitives' and its references'."""
    return Counter(
        [_stem(one.group_id) for page in plan.pages for one in page.primitives if one.group_id]
        + [_stem(block.group_id) for page in plan.pages for block in page.blocks]
    )


def _picture_share(plan: PagePlan) -> float:
    """The share of pages that draw at least one picture."""
    drawn = sum(1 for page in plan.pages if any(one.type == "picture" for one in page.primitives))
    return drawn / len(plan.pages)


# --- one part of the distance at a time -----------------------------------------------


def _cover_distance(first: CoverShape, second: CoverShape) -> float:
    """The share of the cover's three facts that differ."""
    facts = (
        first.lead_kind != second.lead_kind,
        first.picture != second.picture,
        first.blocks != second.blocks,
    )
    return sum(facts) / len(facts)


def _sequence_distance(first: tuple[str, ...], second: tuple[str, ...]) -> float:
    """Levenshtein distance over the longer arc: insertions, deletions and renames."""
    if not first or not second:
        return 0.0 if first == second else 1.0
    previous = list(range(len(second) + 1))
    for row, one in enumerate(first, 1):
        current = [row]
        for column, two in enumerate(second, 1):
            current.append(
                min(
                    previous[column] + 1,
                    current[column - 1] + 1,
                    previous[column - 1] + (one != two),
                )
            )
        previous = current
    return previous[-1] / max(len(first), len(second))


def _histogram_distance(first: dict[str, int], second: dict[str, int]) -> float:
    """Half the L1 distance between two normalised block histograms."""
    first_total, second_total = sum(first.values()), sum(second.values())
    if not first_total or not second_total:
        return 0.0 if first_total == second_total else 1.0
    return (
        sum(
            abs(first.get(key, 0) / first_total - second.get(key, 0) / second_total)
            for key in first.keys() | second.keys()
        )
        / 2
    )


def _ratio_distance(first: int, second: int) -> float:
    """How much longer one is than the other, over the longer one."""
    longest = max(first, second)
    return abs(first - second) / longest if longest else 0.0
