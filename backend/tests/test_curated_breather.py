"""The rest page: what it prints, and where it sits (amendment 11 §2c, Judge1 #10)."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import (
    ArtDirection,
    ArtMove,
    Reason,
    TextRun,
)
from app.curated.flow.furniture.breather import arc
from tests.test_curated_pacing_flow import _arc_state, _headed_sections, plan_of


@pytest.mark.parametrize(
    "moves",
    [
        [],
        [
            ArtMove(
                code="breathing_page",
                on=False,
                params={"why": "no_dense_run"},
                reason=Reason(
                    kind="art", code="art.breathing_page_refused", params={"why": "no_dense_run"}
                ),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={"because": "text_run", "slot": "i1", "articles": 2, "words": 1000},
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={
                    "because": "rows",
                    "slot": "desk-a",
                    "before": 8,
                    "after": 8,
                    "form": "still",
                },
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={"because": "text_run", "slot": "wrong", "articles": 2, "words": 3800},
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
    ],
)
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
