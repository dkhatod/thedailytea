"""Red tests for the one ledger's cost and room rules (TASK-DK0449).

No corpus text: these are hand-built facts and a hand-built sitting. The rules are
probed at the boundary the paper consumes — a number must come from what prints,
and a desk's room must follow design §14.4.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.editor.desks import open_desks
from app.curated.editor.ledger import (
    printed_minutes,
    room_shares,
    source_remainder,
)
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, make_plan


def test_printed_words_cost_their_reading_time_with_a_quarter_minute_floor() -> None:
    """238 words is a minute; a short brief cannot cost less than a quarter."""
    assert printed_minutes(238, 238) == 1.0
    assert printed_minutes(60, 238) == pytest.approx(0.25)
    assert printed_minutes(0, 238) == 0.0
    with pytest.raises(ValueError):
        printed_minutes(10, 0)


def test_the_source_length_is_a_separate_key_and_the_rest_is_the_remainder() -> None:
    """A twelve-minute article whose opening costs half a minute holds 11.5 more."""
    source = source_remainder(source_minutes=12, printed=0.5)
    assert source == pytest.approx(11.5)
    assert source_remainder(source_minutes=2, printed=2) == 0
    assert source_remainder(source_minutes=1, printed=2) == 0


def test_room_follows_design_14_4_weights_day_factor_and_cap() -> None:
    """A 60-minute sitting splits by 1/2/0.5 weights by largest remainder."""
    shares = room_shares(
        sitting=60,
        weights={"news": 1.0, "long_reads": 2.0, "other": 0.5},
        factors={"news": 1.0, "long_reads": 1.0, "other": 1.0},
        lead_desk=None,
    )
    assert shares == {"news": 17, "long_reads": 34, "other": 9}


def test_the_sixty_percent_cap_yields_to_the_lead_desk() -> None:
    """A desk holding the lead may take more than 60% of the sitting."""
    capped = room_shares(
        sitting=20,
        weights={"news": 3.0, "long_reads": 1.0},
        factors={"news": 1.0, "long_reads": 1.0},
        lead_desk=None,
    )
    assert capped == {"news": 12, "long_reads": 8}
    with_lead = room_shares(
        sitting=20,
        weights={"news": 3.0, "long_reads": 1.0},
        factors={"news": 1.0, "long_reads": 1.0},
        lead_desk="news",
    )
    assert with_lead == {"news": 15, "long_reads": 5}


def test_the_day_factor_is_clamped_and_uses_largest_remainder() -> None:
    """A quiet desk loses half its usual weight; an eleventh minute goes by remainder."""
    shares = room_shares(
        sitting=10,
        weights={"a": 1.0, "b": 1.0, "c": 1.0},
        factors={"a": 4.0, "b": 0.1, "c": 1.0},
        lead_desk=None,
    )
    assert shares == {"a": 6, "b": 1, "c": 3}


def test_a_full_item_costs_its_printed_body_words_not_its_stated_length() -> None:
    """The ledger charges the body the paper prints, not the length the source stated."""
    from app.curated.editor.ledger import printed_cost

    item = facts("i1", minutes=12, words=238)
    assert printed_cost(item, "full", 238) == pytest.approx(1.0)
    assert item.length is not None and item.length.value == 12


def _sitting() -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    """The contract fixture: one 714-word feature and one 120-word rundown row.

    The reader leaves every minutes-costing desk but News out, so News is the one
    reading desk and holds the whole sitting's room (§14.4 shares the sitting among
    every minutes-costing desk the style opens; the house style opens three).
    """
    item = facts("gap-i1", minutes=12, words=714, source="gap-src")
    short = facts("gap-i2", minutes=2, words=120, source="gap-src")
    style = load_style()
    costing = [
        row.id
        for row in open_desks(style)
        if style.formats[row.format].costs_minutes and row.id != "news"
    ]
    sitting = replace(
        edition(item, short, source_desks={"gap-src": "news"}),
        desk_hidden=frozenset(costing),
    )
    plan = make_plan(sitting)
    return plan, {item.item_id: item, short.item_id: short}


def test_every_items_estimate_prices_the_editor_cut() -> None:
    """The estimate and the first compose price the same editor-owned body."""
    plan, pool = _sitting()
    settled = compose_plans(style=load_style(), editorial=plan, facts=pool).page_plans["a4"].ledger
    assert settled is not None
    wpm = plan.ledger.words_per_minute
    for feature in plan.features:
        key = f"item.{feature.item_id}.printed"
        estimate = plan.ledger.numbers[key].value
        actual = settled.number(key).value
        assert abs(estimate - actual) <= printed_minutes(10, wpm), (
            feature.item_id,
            estimate,
            actual,
        )


def test_a_desks_estimated_printed_minutes_are_its_items_not_its_room() -> None:
    """The printed key names the sum of the item estimates, not the room.

    One reading desk is open (Long reads is opt-in, ruling D131), so News holds the whole
    60-minute sitting's room; its printed minutes are still its own items'.
    """
    plan, _ = _sitting()
    desk = next(d for d in plan.desks if d.desk_id == "news")
    items = sum(plan.ledger.numbers[f"item.{item_id}.printed"].value for item_id in desk.item_ids)
    assert plan.ledger.numbers["desk.news.printed"].value == pytest.approx(items)
    assert plan.ledger.numbers["desk.news.room"].value == pytest.approx(60)
