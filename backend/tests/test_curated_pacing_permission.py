"""Pacing permission and refusal bytes on the flow record."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import ArtDirection, ArtMove, Feature, Reason, TextRun
from app.curated.contracts.facts import BodyBlock
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.breather import SECTION, arc
from app.curated.flow.section_types import Built, Section
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_pacing_flow import (
    A4,
    FULL,
    STYLE,
    WIDTH,
    article_section,
    head_part,
    make_desks_plan,
    move_rows,
    move_text,
    rows_state,
    still_item,
    text_state,
)


def test_rows_with_no_still_in_facts_refuses_without_a_quote_or_opener() -> None:
    left_ids = tuple(f"a{n}" for n in range(1, 9))
    right_ids = tuple(f"b{n}" for n in range(1, 9))
    quote = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
    first = facts("a1", words=100).model_copy(
        update={"body": [quote, *facts("a1", words=100).body]}
    )
    pool = [
        first,
        *[facts(item_id, words=100) for item_id in left_ids[1:]],
        *[facts(item_id, words=100) for item_id in right_ids],
        facts("lead", words=100),
    ]
    by_id = {item.item_id: item for item in pool}
    plan = make_desks_plan(by_id, left_ids=left_ids, right_ids=right_ids)
    plan = plan.model_copy(update={"art": ArtDirection(moves=[move_rows()])})
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(
            name="article", section_id="left-1", items=(), features=left_ids[:4], desk_id="news"
        ),
        Section(
            name="article", section_id="left-2", items=(), features=left_ids[4:], desk_id="news"
        ),
        Section(
            name="article",
            section_id="right-1",
            items=(),
            features=right_ids[:4],
            desk_id="watching",
        ),
        Section(
            name="article",
            section_id="right-2",
            items=(),
            features=right_ids[4:],
            desk_id="watching",
        ),
    ]
    state = Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=sections,
    )
    result = arc(state)
    assert [s.section_id for s in result] == [s.section_id for s in sections]
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "spent_art"
    assert refuses[0].params["available"] == 0


@pytest.mark.parametrize(
    ("params", "because_expected"),
    [
        ({"because": "rows", "slot": "news", "before": 8, "after": 8}, "invalid_permission"),
        (
            {"because": "rows", "slot": "news", "before": 8, "after": 8, "form": "opener"},
            "invalid_permission",
        ),
        (
            {
                "because": "text_run",
                "slot": "wrong",
                "articles": 2,
                "words": 2600,
                "form": "opener",
            },
            "invalid_permission",
        ),
        (
            {"because": "text_run", "slot": "a1", "articles": 2, "words": 2600, "form": "still"},
            "invalid_permission",
        ),
    ],
)
def test_flow_rejects_inconsistent_or_missing_permission(params, because_expected) -> None:
    if params["because"] == "rows":
        state, before = rows_state()
    else:
        state, _a, _b = text_state(drawn_still=True, head_b=(head_part(),))
        before = list(state.sections)
    state.plan = state.plan.model_copy(
        update={
            "art": ArtDirection(
                moves=[
                    ArtMove(
                        code="breathing_page",
                        on=True,
                        params=params,
                        reason=Reason(kind="art", code="art.breathing_page", params={}),
                    )
                ]
            )
        }
    )
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == because_expected


def test_text_still_only_permission_spent_refuses_without_head_fallback() -> None:
    state, _a, b = text_state(drawn_still=True, head_b=(head_part(),))
    b_blank = b.model_copy(update={"title": "  "})
    state.facts = {**state.facts, "b1": b_blank}
    state.plan = state.plan.model_copy(
        update={
            "art": ArtDirection(
                moves=[
                    ArtMove(
                        code="breathing_page",
                        on=True,
                        params={
                            "because": "text_run",
                            "slot": "a1",
                            "articles": 2,
                            "words": 2600,
                            "form": "still",
                        },
                        reason=Reason(kind="art", code="art.breathing_page", params={}),
                    )
                ]
            )
        }
    )
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "spent_art"


def test_flow_picks_lawful_still_over_higher_ranked_commercial_decoy() -> None:
    decoy = still_item("a1", words=1300, w=4000, h=4000).model_copy(
        update={"title": "Deals under $50", "deck": "Where to buy"}
    )
    lawful = still_item("b1", words=1300, w=1200, h=1000)
    by_id = {"a1": decoy, "b1": lawful, "lead": facts("lead", words=100)}
    run = TextRun(articles=2, words=2600, first="a1", last="b1", ids=("a1", "b1"))
    plan = edit(edition(decoy, lawful, by_id["lead"], preset=FULL)).model_copy(
        update={
            "desks": [],
            "text_run": run,
            "lead": "lead",
            "order": ["lead", "a1", "b1"],
            "features": [
                Feature(
                    item_id=item_id,
                    mode="full",
                    weight=100,
                    reasons=[Reason(kind="signal", code="fresh")],
                )
                for item_id in ("a1", "b1")
            ],
            "art": ArtDirection(moves=[move_text(("a1", "b1"), 2600)]),
        }
    )
    sections = [
        Section(name="cover", section_id="cover", items=()),
        article_section(decoy, "a"),
        article_section(lawful, "b"),
    ]
    state = Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=sections,
    )
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", SECTION, "b"]
    rest = result[2]
    assert rest.items[0].group_id == "air:b1"
