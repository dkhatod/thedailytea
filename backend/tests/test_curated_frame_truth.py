"""Reading time belongs to the edition's words, not to the frame that prints them.

A4 and phone choose different fit steps. Until r11 the ledger settled `edition.read` from the
paragraphs that step printed, so one edition told an A4 reader `32 min` and a phone reader
`30¾ min` (OakNova, 23 November). These tests read composed pages, not the editor's estimate.
"""

from __future__ import annotations

import pytest

from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

_CORPUS_MARK = "the open corpus is not checked in"


def _printed_read_values(page_plan) -> set[float]:
    values = {
        number.value
        for page in page_plan.pages
        for primitive in page.primitives
        for number in primitive.numbers
        if number.key == "edition.read"
    }
    assert values, "the paper states its reading minutes somewhere"
    return values


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_one_edition_reads_the_same_minutes_in_a4_and_phone() -> None:
    """The live day printed two different reading figures for one set of words."""
    day = next(
        (entry for entry in real_day_plans() if entry[0] == "live-2026-11-16-desks"),
        None,
    )
    assert day is not None, "the live desk day is in the open corpus"
    _name, plan, pool = day
    facts = {item.item_id: item for item in pool}
    plans = compose_plans(style=load_style(), editorial=plan, facts=facts, frames=("a4", "phone"))
    values = {
        frame: _printed_read_values(page_plan) for frame, page_plan in plans.page_plans.items()
    }
    assert len(set().union(*values.values())) == 1, values
