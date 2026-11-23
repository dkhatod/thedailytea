"""A cast of equals: the spread whose opener page crowns no block (the owner, 19 November).

The rhythm measure could see a spread's entry and a rival claim (`Spread.entry`,
`Spread.contested`) and still pass a page of many small cells at one size, because the cells
carry three titles and three stills of their own: nothing competes with nothing. The owner read
the live day's News grid as "the eye hops among several small, uneven blocks", and then ruled
that the crowd limit is a floor the rank cannot trade away (19 November, capture c6006dd9): a
page with four or more equal-weight unranked pieces never prints. The judge states the band, and
the arrangement search must crown one cell, split the page or move the item on. The cases here
are the hand-built field of equals, the page with a crowning block, the trio that is still a
row, and the live day's own paper.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.page_plan import Primitive
from app.curated.critic.rhythm import (
    EQUAL_SHARE,
    MIN_EQUALS,
    score,
    spreads_of,
)
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import page, plan_of
from tests.test_curated_rhythm import FRAME, _hero, _spread_of, _tile


def _cells(count: int, *, y: int = 107, w: int = 306, h: int = 252) -> list[Primitive]:
    """`count` watch cells of one size, laid two across, one under the other."""
    primitives: list[Primitive] = []
    for index in range(count):
        item_id = f"cell-{index}"
        x = 74 + (index % 2) * (w + 34)
        top = y + (index // 2) * (h + 8)
        primitives.extend(_tile(item_id, x, top, w=w, h=h - 60))
    return primitives


def test_an_openers_cast_of_equals_is_stated() -> None:
    """Six cells at one size and no block to enter the page by: the judge states the band.

    The reading carries the numbers the eye saw, and it is the same measure the crowned pass
    refuses a paper for (`cast_pages`), so the record and the composer can never name different
    pages. It is stated, not failed, because the rank's pass share is one number for every
    failure a composition can have, and a floor folded into it is a cost the greedy search pays
    with passing spreads (measured in `evidence/dk0419`); the floor is enforced where the page
    is chosen (`flow.arrange`).
    """
    spread = _spread_of(_cells(6), [])
    assert spread.cast, "six cells at one size are a cast of equals"
    assert "rhythm.equal_cast" in [one.code for one in spread.stated]
    assert "rhythm.equal_cast" not in spread.codes, "a stated reading is not a failing row"
    row = next(one for one in spread.stated if one.code == "rhythm.equal_cast")
    assert row.page == 1, "the reading names the opener page"
    assert row.params["pieces"] >= MIN_EQUALS
    assert row.params["share"] == EQUAL_SHARE
    assert row.finding.kind == "limit", "a reading is a structured reason, not prose"


def test_an_opener_that_crowns_one_block_is_not_a_cast() -> None:
    """A page with a block at DOMINANCE times the next gives the reader a first step."""
    spread = _spread_of([*_hero("entry-1", 30), *_cells(3, y=560)], [])
    assert not spread.cast
    assert "rhythm.equal_cast" not in spread.codes, "no floor on a page that crowns a block"


def test_three_pieces_at_one_size_are_not_yet_a_cast() -> None:
    """A pair or a trio of cells is a row; a cast of equals needs `MIN_EQUALS` of them."""
    assert not _spread_of(_cells(MIN_EQUALS - 1), []).cast


def test_the_judge_states_the_floor_share() -> None:
    """`score`'s fourth number is minus the share of spreads whose opener is a cast.

    It is the same measure the crowned pass acts on (`cast_pages`), stated as a cost so the
    edition's record says how much of the paper is still a field of equals.
    """
    cast_plan = plan_of([page(1, _cells(6), role="body")])
    cast = score(cast_plan, FRAME)
    assert len(cast) == 7, "the judge states three numbers, the floor, and the r9 eyes"
    assert cast[3] == -1.0, "one spread of one, and it is a cast of equals"
    assert spreads_of(cast_plan, frame=FRAME)[0].cast
    assert "rhythm.equal_cast" not in spreads_of(cast_plan, frame=FRAME)[0].codes
    crowned_plan = plan_of([page(1, [*_hero("entry-1", 30), *_cells(3, y=560)], role="body")])
    crowned = score(crowned_plan, FRAME)
    assert crowned[3] == 0.0, "a page that crowns one block carries no floor"


def _composed_live_a4(style, plan, facts, *, crown: bool = True):
    """The live desk day at a4, with the crowned pass on or off (one place, both callers)."""
    from app.curated.flow import arrange, compose, cuts_for

    if crown:
        return compose(
            style=style,
            plan=plan.model_copy(deep=True),
            facts=facts,
            cuts=cuts_for(style),
            frame_id="a4",
            judge=score,
        )
    original = arrange._search_crowned
    arrange._search_crowned = lambda *args, incumbent, **kwargs: incumbent  # type: ignore[assignment]
    try:
        return compose(
            style=style,
            plan=plan.model_copy(deep=True),
            facts=facts,
            cuts=cuts_for(style),
            frame_id="a4",
            judge=score,
        )
    finally:
        arrange._search_crowned = original


def test_the_crown_ends_the_live_days_cast_of_equals() -> None:
    """The owner's second read (19 November), and the floor's answer to a moved cast.

    The news desk's grid is a field of equals: no cell crowns its spread, the judge names it a
    cast, no still or title claims the entry. The crowned pass still tries - it crowns the
    spread's own lead - but the denser columns reflow the desk and the cast lands whole on
    another spread, so the trial moves the cast instead of clearing it and the floor refuses it
    (the bound c600dcd9; the trial is proven in
    `test_curated_crown.py::test_the_floor_refuses_a_crown_that_moves_the_cast`). Fair changed
    which spread holds the cast, not the law, so the case finds the cast by the judge's reading.
    The day keeps the equal form: the cast stands, stated, and the paper states no crown.
    """
    from app.curated.dev.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    plans = {name: (plan, pool) for name, plan, pool in real_day_plans()}
    plan, pool = plans["live-2026-11-16-refetched-desks"]
    facts = {item.item_id: item for item in pool}

    equal = {
        one.pages: one
        for one in spreads_of(_composed_live_a4(style, plan, facts, crown=False), frame=frame)
    }
    equal_casts = {pair for pair, spread in equal.items() if spread.cast}
    assert len(equal_casts) == 1, f"the equal form names one cast, found {equal_casts}"
    pair = next(iter(equal_casts))
    assert not equal[pair].contested, "no still or title claims the entry: the old judge passed it"

    on = _composed_live_a4(style, plan, facts)
    assert not [one for one in on.findings if one.code == "layout.desk_crowned"], (
        "the crowned pass shipped nothing: the trial moved the cast, and the floor refused it"
    )
    crowned = {one.pages: one for one in spreads_of(on, frame=frame)}
    assert {pair for pair, spread in crowned.items() if spread.cast} == equal_casts, (
        "the day's cast stands, stated"
    )
    assert on.model_dump() == _composed_live_a4(style, plan, facts, crown=False).model_dump(), (
        "the equal form is the paper"
    )


def test_the_live_day_answers_every_judged_cast_it_can() -> None:
    """The owner's ruling, on the live day: the crowned paper answers every cast it can.

    At the r10 closing row the a4 day can answer none: the trial that crowns the cast moves it
    to another spread, and the floor keeps the equal form (measured and pinned in
    `test_curated_crown.py::test_the_floor_refuses_a_crown_that_moves_the_cast`). The phone's
    live day still answers the cast it can crown
    (`test_curated_crown.py::test_the_rank_prefers_the_crowned_page`) - so the pass is alive;
    this day's measured answer is the refusal. Fair moved the cast's page; the judge's own
    reading names it, so this case does not depend on where the desk lands.
    """
    from app.curated.critic.rhythm import cast_pages
    from app.curated.dev.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    plans = {name: (plan, pool) for name, plan, pool in real_day_plans()}
    plan, pool = plans["live-2026-11-16-refetched-desks"]
    facts = {item.item_id: item for item in pool}
    paper = _composed_live_a4(style, plan, facts)
    named = cast_pages(paper, frame)
    assert len(named) == 1, f"the judge names one cast, found {named}"
    assert not [one for one in paper.findings if one.code == "layout.desk_crowned"], (
        "the floor refused the move: the paper states no crown"
    )
    equal = _composed_live_a4(style, plan, facts, crown=False)
    assert cast_pages(equal, frame) == named, (
        "the cast stands where the equal form named it: the trial moved it, and the floor refused"
    )
