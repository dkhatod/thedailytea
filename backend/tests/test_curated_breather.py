"""The rest page: what it prints, and where it sits (amendment 11 §2c, Judge1 #10)."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import (
    ArtDirection,
    TextRun,
)
from app.curated.flow.furniture.breather import SECTION, arc
from tests.test_curated_pacing_flow import (
    _arc_state,
    _headed_sections,
    arc_moves,
    head_part,
    plan_of,
    rows_state,
    text_state,
)


@pytest.mark.parametrize("moves", arc_moves())
def test_arc_cannot_invent_an_opener(moves) -> None:
    plan, by_id = plan_of(1000, 1000)
    plan = plan.model_copy(
        update={
            "art": ArtDirection(moves=moves),
            "text_run": TextRun(articles=2, words=1000, first="i1", last="i2", ids=("i1", "i2")),
        }
    )
    sections = _headed_sections()
    before = list(sections)
    result = arc(_arc_state(plan, by_id, sections))
    assert list(result) == before
    assert [s.starts_page for s in result] == [s.starts_page for s in before]
    assert [s.air for s in result] == [s.air for s in before]
    assert [s.head for s in result] == [s.head for s in before]


def test_the_rest_prints_the_run_s_own_quote_when_it_has_no_still() -> None:
    state, _a, b = text_state(drawn_still=True, head_b=(head_part(),))
    quote = b.body[0].model_copy(update={"kind": "quote", "by": "Ana Ruiz"})
    state.facts = {**state.facts, "b1": b.model_copy(update={"body": (quote, *b.body[1:])})}
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", "opener", "b"]
    assert not any(s.name == SECTION for s in result)


def test_the_rest_sits_after_the_section_it_answers_and_closes_its_page() -> None:
    state, _original = rows_state()
    result = arc(state)
    assert [s.section_id for s in result] == [
        "cover",
        "left-1",
        "left-2",
        SECTION,
        "right-1",
        "right-2",
    ]
    assert result[4].starts_page is True


def test_a_rest_is_never_the_last_section() -> None:
    state, _original = rows_state()
    state.sections = [s for s in state.sections if s.desk_id != "watching"]
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    assert not any(s.name == SECTION for s in result)
