"""Pacing home ownership: rows spans count own-desk ink and veto duplicate homes."""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.pacing import rest_still_rank
from app.curated.contracts.page_plan import TextLine
from app.curated.flow.columns import Item
from app.curated.flow.furniture.breather import SECTION, arc
from app.curated.flow.section_types import Section
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import drawn_picture
from tests.test_curated_pacing_flow import rows_state, still_item


def _refusals(result):
    return [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]


def test_rows_reviewer_duplicate_still_does_not_fill_left_desk_density() -> None:
    state, _ = rows_state()
    state.facts = {
        **state.facts,
        "b1": still_item("b1", words=100, w=4000, h=3000),
    }
    state.sections[2] = replace(state.sections[2], features=("a5", "a6", "a7", "b1"))
    original = [s.section_id for s in state.sections]
    result = arc(state)
    assert [s.section_id for s in result] == original
    assert not any(s.name in (SECTION, "opener") for s in result)
    refuses = _refusals(result)
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "density"
    assert refuses[0].params["before"] == 7
    assert refuses[0].params["after"] == 8


def test_rows_eight_own_unique_still_positive() -> None:
    state, original = rows_state()
    result = arc(state)
    assert [s.section_id for s in result] == [
        "cover",
        "left-1",
        "left-2",
        SECTION,
        "right-1",
        "right-2",
    ]
    assert result[3].items[0].group_id == "air:a1"
    realization = [r for r in result.pairing_returns if r.code == "art.breathing_page"]
    assert realization[0].params["before"] == 8
    assert realization[0].params["after"] == 8
    assert [s.section_id for s in state.sections] == [s.section_id for s in original]


def test_rows_foreign_primary_id_in_span_vetoes_even_with_eight_own() -> None:
    state, _ = rows_state()
    state.facts = {
        **state.facts,
        "b1": still_item("b1", words=100, w=4000, h=3000),
    }
    state.sections[2] = replace(state.sections[2], features=("a5", "a6", "a7", "a8", "b1"))
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = _refusals(result)
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "lost_neighbor"


def test_rows_same_feature_in_both_desks_vetoes() -> None:
    state, _ = rows_state()
    state.sections[3] = replace(state.sections[3], features=("b1", "b2", "b3", "b4", "a8"))
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = _refusals(result)
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "lost_neighbor"


def test_rows_same_item_in_both_desks_vetoes() -> None:
    state, _ = rows_state()
    foreign = Item(
        kind="line",
        height_px=10,
        role="body",
        block_kind="paragraph",
        group_id="body:0",
        block_index=0,
        item_id="a8",
        lines=(TextLine(text="word", width_px=100),),
    )
    state.sections[3] = replace(state.sections[3], items=(foreign,))
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = _refusals(result)
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "lost_neighbor"


def test_rows_duplicate_home_outside_the_two_spans_vetoes() -> None:
    state, _ = rows_state()
    state.sections.insert(
        1, Section(name="notice", section_id="notice", items=(), features=("a1",))
    )
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = _refusals(result)
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "lost_neighbor"


def test_rest_still_rank_uses_aspect_label_for_an_unmeasured_photo() -> None:
    item = facts("a1", words=100).model_copy(
        update={
            "picture": drawn_picture(
                url="https://example.test/a1.jpg",
                kind="photograph",
                unsized=True,
                aspect="3:2",
            )
        }
    )
    assert item.picture is not None
    assert rest_still_rank("a1", item) == (0, 1.5, "a1")
