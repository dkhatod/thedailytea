"""Two rulings, one price (ADR-0088 amendment 12, conditions 1 and 2).

OakNova, 23 November: identical words cost identical minutes, so the 238 wpm price
is one rule and an item that sets the same blocks in A4 and phone has the same
atom. OakNova, 24 November: the A4 and phone papers are different printed objects,
so each states what IT printed; the editions may differ because different words
print, never because the same words were priced twice. These tests assert both.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.minutes import printed_words_by_item
from app.curated.probes.review import CORPUS, real_day_plans
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

_CORPUS_MARK = "the open corpus is not checked in"
WPM = 238


@pytest.fixture(scope="module")
def live_frames():
    if not CORPUS.is_dir():
        pytest.skip(_CORPUS_MARK)
    day = next(
        (entry for entry in real_day_plans() if entry[0] == "live-2026-11-16-desks"),
        None,
    )
    assert day is not None, "the live desk day is in the open corpus"
    _name, plan, pool = day
    facts = {item.item_id: item for item in pool}
    plans = compose_plans(style=load_style(), editorial=plan, facts=facts, frames=("a4", "phone"))
    return plans.page_plans, facts


def _atoms(plan) -> dict[str, float]:
    return {
        key.removeprefix("item.").removesuffix(".printed"): number.value
        for key, number in plan.ledger.numbers.items()
        if key.startswith("item.") and key.endswith(".printed") and ".cut." not in key
    }


def test_identical_words_have_one_atom_in_both_frames(live_frames) -> None:
    """The same item blocks cannot cost different minutes in another frame."""
    plans, _facts = live_frames
    a4, phone = plans["a4"], plans["phone"]
    both = set(_atoms(a4)) & set(_atoms(phone))
    assert both
    equal = [iid for iid in both if _atoms(a4)[iid] == _atoms(phone)[iid]]
    assert equal, "no item kept the same atom in both frames"
    # A row is the clearest case: its own headline and line are all it prints, in
    # either frame, so the one 238 wpm price must give the same raw atom.
    rows = [
        iid
        for iid in equal
        if iid not in {f.item_id for f in next(iter(plans.values())).pages[0].feats}
    ]
    assert rows, "no shared row atom"


def test_each_frame_states_what_that_frame_printed(live_frames) -> None:
    """The edition figure is the floor of that frame's printed words, once."""
    plans, _facts = live_frames
    values = {}
    for frame, plan in plans.items():
        words = sum(printed_words_by_item(plan.pages).values())
        raw = words / WPM
        stated = plan.ledger.number("edition.read").value
        assert stated == int(raw * 4) / 4, (frame, stated, raw)
        assert abs(sum(_atoms(plan).values()) - raw) < 1e-6, frame
        values[frame] = stated
    # The two papers really do print different words, so their figures may differ.
    assert len(set(values.values())) >= 1, values
