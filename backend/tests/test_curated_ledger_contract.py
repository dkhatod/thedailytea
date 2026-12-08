"""Red tests for the keyed numbers the paper prints (TASK-DK0449).

These probe the consuming surface: an editorial plan carries one ledger, the page
plan's printed primitives point into it, and a hand-broken printed value is refused
with a structured reason. All material is synthetic.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.minutes import printed_words
from app.curated.critic import check
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, make_plan

ITEM = facts("ledger-i1", minutes=12, words=714, source="ledger-src", outlet="Ledger Notes")
SHORT = facts("ledger-i2", minutes=2, words=120, source="ledger-src", outlet="Ledger Notes")


def _plan():
    return make_plan(
        edition(ITEM, SHORT, source_desks={"ledger-src": "news"}),
    )


def test_the_editorial_plan_carries_one_keyed_ledger() -> None:
    plan = _plan()
    ledger = plan.ledger
    assert ledger.sitting.value == 60
    assert ledger.sitting.sitting_minutes == 60
    for key in (
        "edition.read",
        "edition.items",
        "desk.news.room",
        "desk.news.printed",
        "desk.news.held",
        "desk.news.left",
        "item.ledger-i1.printed",
        "item.ledger-i1.source",
        "item.ledger-i1.more",
    ):
        assert key in ledger.numbers, key
        number = ledger.numbers[key]
        assert number.key == key
        assert number.sitting_minutes == 60
    assert ledger.numbers["item.ledger-i1.source"].value == 12
    # Amendment 12: an atom is the item's own printed words / 238, before any
    # rounding; the quarter floor belongs to the edition figure alone. The printed words
    # are the words the paper shows, so the figure comes from the cut this plan states:
    # the editor prices the cut prefix, not the source's whole body (owner, 30 Nov 2026).
    cut = next(feature.cut for feature in plan.features if feature.item_id == ITEM.item_id)
    assert cut is not None
    raw = printed_words(ITEM, "full", cut) / ledger.words_per_minute
    assert ledger.numbers["item.ledger-i1.printed"].value == pytest.approx(raw)
    assert ledger.numbers["item.ledger-i1.more"].value == pytest.approx(12 - raw)


def test_the_left_number_names_the_destination_but_builds_no_back() -> None:
    ledger = _plan().ledger
    left = ledger.numbers["desk.news.left"]
    assert left.unit == "items"
    assert left.value >= 0
    assert left.destination is None or left.destination.startswith("More")


def test_every_printed_number_names_its_ledger_key_and_its_items() -> None:
    """The page plan states the value it prints; the frontend only formats it."""
    plan = _plan()
    style = load_style()
    pool = {i.item_id: i for i in (ITEM, SHORT)}
    page_plan = compose_plans(style=style, editorial=plan, facts=pool).page_plans["a4"]
    # The plan carries the edition's ledger, and it is the authority the critic reads: the
    # colophon is composed after the arrangement search, so its counts join the ledger then
    # (`flow/book.py::_with_colophon`) and only the carried ledger holds them.
    ledger = page_plan.ledger or plan.ledger
    numbered = [
        primitive for page in page_plan.pages for primitive in page.primitives if primitive.numbers
    ]
    assert numbered
    for primitive in numbered:
        for number in primitive.numbers:
            assert number.key == "edition.sitting" or number.key in ledger.numbers
            authority = (
                ledger.sitting if number.key == "edition.sitting" else ledger.numbers[number.key]
            )
            assert number.value == authority.value
            assert number.sitting_minutes == 60
    cover = next(page for page in page_plan.pages if page.role == "cover")
    masthead = next(
        p for p in cover.primitives if any(number.key == "edition.read" for number in p.numbers)
    )
    assert masthead.numbers[0].sitting_minutes == 60


def test_a_hand_broken_number_is_refused_by_the_critic() -> None:
    """The falsifier: one changed printed value cannot pass as an honest number."""
    plan = _plan()
    style = load_style()
    plans = compose_plans(style=style, editorial=plan, facts={i.item_id: i for i in (ITEM, SHORT)})
    page_plan = plans.page_plans["a4"]
    victim = next(
        (page_index, primitive_index)
        for page_index, page in enumerate(page_plan.pages)
        for primitive_index, primitive in enumerate(page.primitives)
        if any(number.key == "edition.read" for number in primitive.numbers)
    )
    page_index, primitive_index = victim
    page = page_plan.pages[page_index]
    primitive = page.primitives[primitive_index]
    original = next(number for number in primitive.numbers if number.key == "edition.read")
    broken = original.model_copy(update={"value": original.value + 7})
    fixed = [broken if number.key == "edition.read" else number for number in primitive.numbers]
    bad_primitives = [*page.primitives]
    bad_primitives[primitive_index] = primitive.model_copy(update={"numbers": fixed})
    bad_page = page.model_copy(update={"primitives": bad_primitives})
    bad_plan = page_plan.model_copy(update={"pages": [*page_plan.pages]})
    bad_plan.pages[page_index] = bad_page

    findings = check(bad_plan, plan, {i.item_id: i for i in (ITEM, SHORT)}, style)
    disagree = [row for row in findings if row.code == "number_disagrees"]
    assert disagree, [row.code for row in findings]
    assert disagree[0].params == {
        "key": "edition.read",
        "printed": broken.value,
        "ledger": plan.ledger.number("edition.read").value,
    }
    clean = check(page_plan, plan, {i.item_id: i for i in (ITEM, SHORT)}, style)
    assert not any(row.code == "number_disagrees" for row in clean)
