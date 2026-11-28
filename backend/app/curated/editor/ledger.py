"""The one edition ledger: every printed minute and count, keyed once.

The editor builds this after selection. It reads only the selected items, their print
modes, the style's reading speed and the sitting (ADR-0088 amendment 10 §1), so the
same inputs always give the same numbers. The flow and the reader never recompute a
number: they read a key. `room_shares` implements design §14.4's weights, clamped
day factor, largest remainder and 60% cap.

The factor's *input* is narrower than §14.4's ideal: `History` states no per-desk
14-edition average, so OakNova's ruling of 22 November fixes every day's factor at 1.
`room_shares` still clamps a factor when history arrives. The limit is recorded in
`evidence/r11-ledger/`, not hidden in the arithmetic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from app.curated.contracts.common import Mode
from app.curated.contracts.editorial import (
    ALSO_PRINT_LIMIT,
    MIN_PRINTED_MINUTES,
    AlsoLine,
    DeskPlan,
    Extent,
    Ledger,
    LedgerNumber,
    printed_minutes,
    source_remainder,
)
from app.curated.contracts.editorial import (
    Ledger as LedgerContract,
)
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import largest_remainder as largest_remainder
from app.curated.editor.modes import minutes, preview_words, printed_cost, printed_words

__all__ = [
    "MIN_PRINTED_MINUTES",
    "EditionLedger",
    "build",
    "day_factor",
    "preview_words",
    "printed_cost",
    "printed_extent",
    "printed_minutes",
    "printed_words",
    "room_shares",
    "room_weights",
    "source_remainder",
]

#: The desk weights of design §14.4, in the reader's room order.
ROOM_WEIGHTS: Mapping[str, float] = {
    "less": 0.5,
    "usual": 1.0,
    "more": 2.0,
}

#: What the room of a non-lead desk may not exceed (§14.4 step 4).
ROOM_CAP_SHARE = 0.6


def room_shares(
    sitting: int,
    weights: Mapping[str, float],
    factors: Mapping[str, float] | None = None,
    *,
    lead_desk: str | None = None,
) -> dict[str, int]:
    """Each paying desk's minutes by §14.4 steps 2-4.

    Weights are the room weights (0.5/1/2), `factors` the clamped day factors, and the
    result is apportioned by largest remainder. A desk other than the lead cannot pass
    60% of the sitting; its excess is offered to the desks that still have room.
    """
    if sitting <= 0 or not weights:
        return dict.fromkeys(weights, 0)
    factors = factors or {}
    raw = {
        desk: max(0.0, float(weight)) * _day_factor(factors.get(desk, 1.0))
        for desk, weight in weights.items()
    }
    if sum(raw.values()) <= 0:
        return dict.fromkeys(weights, 0)
    cap = sitting * ROOM_CAP_SHARE
    shares = dict.fromkeys(weights, 0.0)
    open_desks = set(weights)
    left = float(sitting)
    while open_desks and left > 1e-9:
        pool = {desk: raw[desk] for desk in open_desks}
        total = sum(pool.values())
        if total <= 0:
            break
        granted = largest_remainder(round(left), pool)
        overflow = {
            desk: value for desk, value in granted.items() if desk != lead_desk and value > cap
        }
        if not overflow:
            for desk, value in granted.items():
                shares[desk] += value
            break
        for desk, value in granted.items():
            shares[desk] += min(value, cap) if desk != lead_desk else value
        taken = sum(shares.values())
        left = sitting - taken
        open_desks -= set(overflow)
    return {desk: int(value) for desk, value in shares.items()}


def _day_factor(value: float) -> float:
    """§14.4 step 3's clamp: a busy day doubles, a quiet one halves."""
    return max(0.5, min(2.0, value))


def day_factor(edition_weights: float, usual_weights: float) -> float:
    """`W_today / W_usual`, clamped; unused until desk-weight history exists.

    The editor passes 1 for every desk today (ruling of 22 November 2026). This
    function is the place a future 14-edition average enters, not a second authority.
    """
    if usual_weights <= 0:
        return 1.0
    return _day_factor(edition_weights / usual_weights)


def room_weights(room: str) -> float:
    """The §14.4 weight of a desk's room, defaulting to an ordinary day."""
    return ROOM_WEIGHTS.get(room, 1.0)


@dataclass(frozen=True)
class EditionLedger:
    """The immutable ledger one edition prints from."""

    sitting: int
    words_per_minute: int
    numbers: Mapping[str, LedgerNumber]
    #: The items the sitting pays for. Only these costs sum to `edition.read`.
    feature_ids: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_contract(
        cls, ledger: LedgerContract, *, feature_ids: Sequence[str] = ()
    ) -> EditionLedger:
        """Reopen the editor's estimate in flow, without changing it."""
        return cls(
            sitting=int(ledger.sitting.value),
            words_per_minute=ledger.words_per_minute,
            numbers=MappingProxyType(dict(ledger.numbers)),
            feature_ids=tuple(feature_ids),
        )

    def settle(self, printed_words: Mapping[str, int]) -> EditionLedger:
        """Price the words one frame actually printed and return a new ledger.

        The fit scale may print one paragraph fewer or more, and a frame prints its own
        words; the contract's one settle rule prices them from atoms upward. Keys that
        do not name reading words (the sitting, room, counts, watch, listen) stay.
        """
        settled = self.contract().settle(printed_words)
        return EditionLedger.from_contract(settled, feature_ids=self.feature_ids)

    def number(self, key: str) -> LedgerNumber:
        """The value behind a printed key, or a typed error."""
        if key == "edition.sitting":
            return LedgerNumber(
                key=key,
                value=self.sitting,
                unit="minutes",
                sitting_minutes=self.sitting,
            )
        if key not in self.numbers:
            raise KeyError(f"the ledger has no number `{key}`")
        return self.numbers[key]

    def contract(self) -> Ledger:
        """The ledger as the plan contract carries it, unchanged."""
        return Ledger(
            sitting=self.number("edition.sitting"),
            words_per_minute=self.words_per_minute,
            numbers=dict(self.numbers),
        )


def printed_extent(
    pool: Sequence[ItemFacts],
    printed: Mapping[str, Mode],
    words_per_minute: int,
    preview_paragraphs: int,
    cuts: Mapping[str, object] | None = None,
) -> tuple[dict[str, int], float]:
    """Price the words the paper puts in the reader's hand, once, for the whole edition.

    The editor's estimate and the ledger read the same function: a row's own headline
    and line count, a feature's printed body counts, and the source minutes behind an
    article do not. The fit scale may change a preview's cut later; the edition's
    figure stays the one the editor priced (frame stability, 23 November).
    """
    by_id = {
        item.item_id: (
            printed_words(
                item,
                printed[item.item_id],
                (cuts or {}).get(item.item_id),  # type: ignore[arg-type]
            )
            if item.item_id in printed
            else 0
        )
        for item in pool
    }
    return by_id, printed_minutes(sum(by_id.values()), words_per_minute)


def build(
    *,
    sitting: int,
    words_per_minute: int,
    modes: Mapping[str, Mode],
    pool: Sequence[ItemFacts],
    desks: Sequence[DeskPlan],
    room: Mapping[str, int],
    left: Mapping[str, Sequence[str]],
    extent: Extent,
    counts: Mapping[str, int],
    preview_paragraphs: int,
    printed: Mapping[str, Mode] | None = None,
    cuts: Mapping[str, object] | None = None,
    watch: float = 0,
    listen: float = 0,
    also: Mapping[str, Sequence[AlsoLine]] | None = None,
) -> EditionLedger:
    """Build the whole key set after selection, before any page is composed.

    `room` is each paying desk's §14.4 share; `left` names the items a desk did not
    print, so a held count and a left count always add up to what the desk owned.
    """
    values: dict[str, LedgerNumber] = {}
    # The modes map names features only. When the caller names every item the paper
    # prints (features, rows and briefs), that map is the one owner of printed words.
    printed = printed if printed is not None else modes
    words_by_id, _estimate = printed_extent(
        pool, printed, words_per_minute, preview_paragraphs, cuts=cuts
    )

    def put(
        key: str,
        value: float,
        unit: str,
        *,
        ids: Sequence[str] = (),
        destination: str | None = None,
    ) -> None:
        values[key] = LedgerNumber(
            key=key,
            value=float(value),
            unit=unit,  # type: ignore[arg-type]
            sitting_minutes=sitting,
            item_ids=tuple(ids),
            destination=destination,
        )

    put("edition.read", 0, "minutes")
    put("edition.watch", watch, "minutes")
    put("edition.listen", listen, "minutes")
    put("edition.features", counts.get("features", 0), "items")
    put("edition.rundown", counts.get("rundown", 0), "items")
    put("edition.items", len(pool), "items")
    # The desks that print a row: a desk with material is listed, a quiet one is folded into
    # the one quiet line, so the contents' own count (`N desks`) is a ledger fact (§8).
    put("edition.desks", sum(1 for desk in desks if desk.item_ids), "items")

    for item in pool:
        cost = printed_cost(
            item,
            printed.get(item.item_id, "notice"),
            words_per_minute,
            cut=(cuts or {}).get(item.item_id),
        )
        source = minutes(item)
        later = item.length is not None and item.length.unit != "read"
        put(f"item.{item.item_id}.printed", cost, "minutes", ids=[item.item_id])
        put(
            f"item.{item.item_id}.source",
            source,
            "minutes",
            ids=[item.item_id],
            destination="later" if later else None,
        )
        if not later:
            put(
                f"item.{item.item_id}.more",
                source_remainder(source, cost),
                "minutes",
                ids=[item.item_id],
                destination="reader view",
            )

    for principal, lines in (also or {}).items():
        member_ids = [line.item_id for line in lines]
        put(
            f"story.{principal}.members",
            len(member_ids) + 1,
            "items",
            ids=[principal, *member_ids],
        )
        rest = member_ids[ALSO_PRINT_LIMIT:]
        put(
            f"story.{principal}.more",
            len(rest),
            "items",
            ids=rest,
            destination="More" if rest else None,
        )

    for desk in desks:
        held = list(desk.item_ids)
        left_ids = list(left.get(desk.desk_id, ()))
        put(f"desk.{desk.desk_id}.room", room.get(desk.desk_id, 0), "minutes")
        # The printed key costs the desk's items, never its room: a 30-minute share
        # can hold one 3-minute preview. `settle` sums the same keys from the words
        # flow printed, so the two stages can differ only by the fit lever.
        cost = sum(
            values[f"item.{item_id}.printed"].value
            for item_id in held
            if f"item.{item_id}.printed" in values
        )
        put(f"desk.{desk.desk_id}.printed", cost, "minutes", ids=held)
        put(f"desk.{desk.desk_id}.read", 0, "minutes", ids=held)
        # The minutes a desk borrowed past its usual share: the contents prints it as
        # "N min pooled", so it is a ledger fact. Selection spends it on whole-minute
        # reservations, so the editor's structured `pooled` reason is the authority; the
        # exact printed total (`given_minutes`) is a different figure and never stands in.
        pooled = next(
            (
                float(reason.params.get("minutes", 0))
                for reason in desk.reasons
                if reason.kind == "room" and reason.code == "pooled"
            ),
            0.0,
        )
        put(f"desk.{desk.desk_id}.pooled", pooled, "minutes")
        put(f"desk.{desk.desk_id}.held", len(held), "items", ids=held)
        put(
            f"desk.{desk.desk_id}.left",
            len(left_ids),
            "items",
            ids=left_ids,
            destination="More" if left_ids else None,
        )
    # One settle rule prices the atoms, the edition, the displayed desks and the one
    # Reader View total. The editor and the flow call it on their own word counts, so
    # neither can keep a second estimate of the same figure.
    settled = Ledger(
        sitting=LedgerNumber(
            key="edition.sitting",
            value=sitting,
            unit="minutes",
            sitting_minutes=sitting,
        ),
        words_per_minute=words_per_minute,
        numbers=values,
    ).settle(words_by_id)
    values = dict(settled.numbers)
    for desk in desks:
        held = list(desk.item_ids)
        shown = values[f"desk.{desk.desk_id}.read"].value
        put(f"desk.{desk.desk_id}.read", shown, "minutes", ids=held)
    return EditionLedger(
        sitting=sitting,
        words_per_minute=words_per_minute,
        numbers=MappingProxyType(values),
        feature_ids=tuple(modes),
    )
