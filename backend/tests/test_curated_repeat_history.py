"""History may not print an empty paper (edition 49, 3 Dec 2026).

The reader's paper printed one strip with no body at all, and the reason was not a missing
mechanism: 106 of the 185 items in the pool had already been featured, so `eligible()` refused
every one of them, the selector came back empty, and the plan stated a rundown edition with
`features: 0`. A paper that has printable articles may not print without reading. The repeat
rung admits the day's best printable article and says why.
"""

from __future__ import annotations

from datetime import timedelta

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import ItemFacts
from app.curated.editor import History
from app.curated.editor.select import select
from app.curated.editor.signals import pool_cadence
from tests.curated_editor_fixtures import WHEN, edition, facts, house_bids


def _carry_over(index: int) -> ItemFacts:
    """An item published yesterday: eligible once, never featured (the paper's carry-over)."""
    return facts(
        f"i{index}",
        title=f"Yesterday's story {index}",
        minutes=5,
        words=700,
        published=WHEN - timedelta(days=1),
    )


def test_a_pool_whose_items_were_all_featured_still_prints_reading() -> None:
    pool = [_carry_over(index) for index in range(6)]
    starved = History(featured=tuple(item.item_id for item in pool), opened=frozenset())
    chosen = select(
        edition(*pool, history=starved),
        cadence=pool_cadence(pool),
        cut_rule=HOUSE_RULE,
        bids=house_bids(),
        words_per_minute=238,
    )
    assert chosen, "a pool of printable articles printed no feature at all"
    assert any(placement.mode != "notice" for placement in chosen)
    codes = [reason.code for placement in chosen for reason in placement.reasons]
    assert "editor.repeat_history" in codes, "the repeat is a decision the record must state"


def test_a_fresh_item_is_still_preferred_to_a_repeat() -> None:
    """The rung is the last one: it must not take work from a day that has new material."""
    old = [_carry_over(index) for index in range(4)]
    fresh = facts("fresh", title="Today's story", minutes=5, words=700, published=WHEN)
    starved = History(featured=tuple(item.item_id for item in old), opened=frozenset())
    chosen = select(
        edition(*old, fresh, history=starved),
        cadence=pool_cadence([*old, fresh]),
        cut_rule=HOUSE_RULE,
        bids=house_bids(),
        words_per_minute=238,
    )
    assert chosen, "the fresh item did not print"
    first = chosen[0]
    assert first.item.item_id == "fresh", f"the paper opened on a repeat: {first.item.item_id}"
    assert all(
        reason.code != "editor.repeat_history"
        for placement in chosen
        for reason in placement.reasons
    )
