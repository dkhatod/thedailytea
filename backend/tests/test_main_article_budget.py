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
