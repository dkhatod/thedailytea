"""DK0466: fair selection — cadence from the day's own pool, and a weight a penalty cannot flatten.

Two mechanisms, each pinned here first:

- **Rarity** states a source's cadence measured from the publication dates of the
  items already in the pool (ADR-0088 a10 §6d). The paper's memory refines that
  number later (ADR-0096) through the same signal and the same reason code.
- **The selector's key** orders by the net score, so a variety penalty lowers a
  candidate instead of flattening it to a tie, and two equal reading candidates
  are separated by substance rather than by brevity.

The pooled desk loop starts each offer from fresh penalties, so the lead and
every desk before it are forgotten; its test sits at the bottom.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import JsonScalar
from app.curated.editor import PRESETS
from app.curated.editor.select import _best, select
from app.curated.editor.signals import score
from tests.curated_editor_fixtures import WHEN, edit, edition, facts, house_bids


def _rarity(item_id: str, pool) -> dict[str, JsonScalar] | None:
    """The rarity reason an item earns from this pool, or `None` when it earns none."""
    item = next(item for item in pool if item.item_id == item_id)
    _, reasons = score(item, edition(*pool), remaining=60, bids=house_bids())
    found = next((reason for reason in reasons if reason.code == "rarity"), None)
    return None if found is None else dict(found.params)


def _best_id(items, penalties: dict[str, int]) -> str:
    """The id `_best` picks from a pool, with the penalties stated rather than earned."""
    chosen = _best(
        items,
        edition(*items),
        remaining=60,
        penalties=penalties,
        readings=0,
        notices=0,
        bids=house_bids(),
        cut_rule=HOUSE_RULE,
        words_per_minute=238,
    )
    assert chosen is not None
    return chosen[0].item_id


# --- Rarity from the pool's own dates -----------------------------------------


def test_rarity_is_measured_from_the_pool_dates() -> None:
    """Two items a fortnight apart say the source publishes about twice a month."""
    pool = [
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=14)),
    ]
    assert _rarity("a", pool) == {"who": "Harbour Notes", "every": "twice a month"}


def test_rarity_uses_the_median_interval_between_items() -> None:
    """One short gap and two long ones: the median gap states the cadence.

    Four dated items make three gaps (1, 3 and 30 days). The median is 3, so the
    paper says "a few times a week"; the freshest gap alone would have said "every
    day" and the oldest "once a month".
    """
    pool = [
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=1)),
        facts("c", minutes=2, published=WHEN - timedelta(days=4)),
        facts("d", minutes=2, published=WHEN - timedelta(days=34)),
    ]
    assert _rarity("a", pool) == {"who": "Harbour Notes", "every": "a few times a week"}


def test_rarity_is_silent_for_a_source_with_one_item() -> None:
    """Negative control: one item states no interval, so the paper invents none."""
    pool = [facts("only", minutes=2)]
    assert _rarity("only", pool) is None


def test_rarity_is_silent_for_items_of_one_day() -> None:
    """Negative control: twelve posts in one day measure no interval between days."""
    pool = [facts(f"w{i}", minutes=2, published=WHEN) for i in range(12)]
    assert _rarity("w0", pool) is None


def test_rarity_reads_each_source_on_its_own_dates() -> None:
    """One source's dates never state another's cadence."""
    pool = [
        facts("wire0", minutes=2, source="wire", creator="W", published=WHEN),
        facts("wire1", minutes=2, source="wire", creator="W", published=WHEN - timedelta(days=1)),
        facts("essay0", minutes=2, source="essay", creator="E", published=WHEN),
        facts(
            "essay1",
            minutes=2,
            source="essay",
            creator="E",
            published=WHEN - timedelta(days=30),
        ),
    ]
    assert _rarity("wire0", pool) == {"who": "Harbour Notes", "every": "every day"}
    assert _rarity("essay0", pool) == {"who": "Harbour Notes", "every": "once a month"}


def test_the_stored_history_refines_the_pool_cadence() -> None:
    """The memory wins when it has a number: the same signal, the same code."""
    pool = [
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=1)),
    ]
    cut = edition(*pool)
    history = replace(cut.history, source_cadence={"src1": 30})
    _, reasons = score(pool[0], replace(cut, history=history), remaining=60, bids=house_bids())
    rarity = next(reason for reason in reasons if reason.code == "rarity")
    assert rarity.params == {"who": "Harbour Notes", "every": "once a month"}


def test_a_featured_item_carries_the_measured_rarity_reason() -> None:
    """The consuming surface: a plan's feature says why the paper gave it room."""
    pool = [
        facts("a", minutes=2, published=WHEN),
        facts("b", minutes=2, published=WHEN - timedelta(days=20)),
    ]
    plan = edit(edition(*pool))
    reasons = plan.features[0].reasons
    assert "rarity" in [reason.code for reason in reasons]
    assert next(reason for reason in reasons if reason.code == "rarity").params == {
        "who": "Harbour Notes",
        "every": "twice a month",
    }


# --- The selector's key: net weight, then substance ---------------------------


def test_a_penalty_lowers_a_candidate_instead_of_flattening_it() -> None:
    """A heavier penalty must not turn the choice into a tie the shorter item wins.

    Both candidates earn 30 points (freshness and fit). The one-minute item is
    penalised below the eight-minute one, so it ranks lower even though brevity
    used to break the tie in its favour: on HEAD both weights clamp to zero and
    `-minutes` gives the crumb the feature (ADR-0088 a10 §6d).
    """
    items = [facts("short", minutes=1), facts("long", minutes=8)]
    assert _best_id(items, {"short": 50, "long": 32}) == "long"


def test_the_net_weight_ranks_before_substance() -> None:
    """Two negative nets still order by their net: the crumb outranks the piece.

    Pins the key's order. With both weights clamped to zero the substance
    tie-break would pick the eight-minute item; the net says the crumb lost less.
    """
    items = [facts("crumb", minutes=1), facts("piece", minutes=8)]
    assert _best_id(items, {"crumb": 32, "piece": 50}) == "crumb"


def test_an_equal_reading_tie_prefers_the_substantial_piece() -> None:
    """Equal points and no penalties: the reader's minutes decide, not the crumb."""
    pool = [
        facts("crumb", minutes=4),
        facts("piece", minutes=8, source="src2", creator="Bea"),
    ]
    assert [
        placement.item.item_id
        for placement in select(edition(*pool), cut_rule=HOUSE_RULE, bids=house_bids())
    ] == [
        "piece",
        "crumb",
    ]


def test_notices_keep_their_own_tie_break() -> None:
    """A notice is a title and a length: two equal notices still put the shorter first."""
    pool = [
        facts("long", kind="video", minutes=9),
        facts("short", kind="video", minutes=3, source="src2", creator="Bea"),
    ]
    assert [
        placement.item.item_id
        for placement in select(edition(*pool), cut_rule=HOUSE_RULE, bids=house_bids())
    ] == [
        "short",
        "long",
    ]


# --- The pooled desk loop -----------------------------------------------------


def test_a_desk_pass_carries_the_kind_the_paper_just_printed() -> None:
    """The lead's kind is worth less in the next desk, not only inside one call.

    The lead is an article. A second fresh article, on another reading desk, must
    then score lower than the lead (the same kind); if every desk pass starts from
    zero it keeps its full 30 points and ties the lead.
    """
    pool = [
        facts("a-lead", minutes=4, source="news1", creator="News"),
        facts("aa-article", minutes=4, source="long1", creator="Reader"),
        facts("zz-video", kind="video", minutes=10, source="long2", creator="Watcher"),
    ]
    plan = edit(
        edition(
            *pool,
            preset=PRESETS["Weekend"],
            source_desks={"news1": "news", "long1": "long_reads", "long2": "long_reads"},
        )
    )
    weights = {feature.item_id: feature.weight for feature in plan.features}
    assert weights["a-lead"] < weights["aa-article"], "the second article carries the lead's kind"


def test_the_selector_states_one_weight_and_its_reasons_per_item() -> None:
    """The narrow output a decision model must also return (design §7.3)."""
    item = facts("a", minutes=3)
    points, reasons = score(item, edition(item), remaining=20, bids=house_bids())
    assert isinstance(points, int) and points >= 0
    assert reasons and all(reason.code for reason in reasons)
