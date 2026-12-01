"""The sitting buys what the paper prints, not the source's full length."""

from __future__ import annotations

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.common import Reason
from app.curated.editor.modes import read_cost


def test_read_cost_uses_the_chosen_cut_when_one_is_supplied() -> None:
    cut = BodyCut(
        kind="full",
        blocks=(),
        body_words=238,
        total_words=4888,
        reason=Reason(kind="editor", code="cut.at_break", params={}),
    )

    class Item:
        length = type("Length", (), {"value": 21, "unit": "read"})()

    item = Item()
    assert read_cost(item, "full", cut=cut, words_per_minute=238) == 1  # type: ignore[arg-type]
    assert read_cost(item, "full", words_per_minute=238) == 21  # type: ignore[arg-type]


def test_a_desk_s_minutes_are_the_sum_of_its_items_prices() -> None:
    """D29: one fact printed once — the desk's total is its items' own priced lengths."""
    from app.curated.contracts.editorial import Ledger, LedgerNumber
    from app.curated.flow.desk_more_count import _printed_minutes

    def price(item: str, minutes: float) -> LedgerNumber:
        return LedgerNumber(
            key=f"item.{item}.printed", value=minutes, unit="minutes", sitting_minutes=30
        )

    numbers = [price("main", 2.0), price("brief", 1.0), price("rest", 9.0)]
    ledger = Ledger(numbers={one.key: one for one in numbers})
    # The desk's two printed stories add up to 3.0; `rest` is held back, so it is not shown.
    assert _printed_minutes(ledger, ("main", "brief")) == 3.0
    # A printed item with no price states nothing; the sum never guesses a minute for it.
    assert _printed_minutes(ledger, ("main", "unpriced")) == 2.0
