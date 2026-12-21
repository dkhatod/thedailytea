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

from app.curated.contracts.page_plan import Primitive
from app.curated.critic.rhythm import (
    EQUAL_SHARE,
    MIN_EQUALS,
    score,
    spreads_of,
)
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
    is chosen (`flow.settle.arrange`).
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
    # The one judge adds three tenths: form, cover and minus sequence cost
    # (ADR-0088 amendment 16 draft §2; critic/rhythm.py::score).
    assert len(cast) == 10, "seven rhythm numbers plus form, cover and sequence"
    assert cast[3] == -1.0, "one spread of one, and it is a cast of equals"
    assert spreads_of(cast_plan, frame=FRAME)[0].cast
    assert "rhythm.equal_cast" not in spreads_of(cast_plan, frame=FRAME)[0].codes
    crowned_plan = plan_of([page(1, [*_hero("entry-1", 30), *_cells(3, y=560)], role="body")])
    crowned = score(crowned_plan, FRAME)
    assert crowned[3] == 0.0, "a page that crowns one block carries no floor"
