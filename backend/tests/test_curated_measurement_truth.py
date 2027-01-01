"""Measurement truth: foot slack, column fill and board air report the ink they measure.

Three defects made composition metrics score noise rather than geometry: recorded foot slack
drifted from the flow foot the critic measures, column fill counted the folio and unclipped
bleeding boxes, and the board's bottom and air omitted the block gap. Each test here fails on
its defect and passes on the shared measurement.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.board import BoardBox, BoardEntry, BoardRules
from app.curated.critic import RULES, Context
from app.curated.critic.fill import fill_of
from app.curated.critic.geometry import (
    column_bottoms,
    measured_slack,
    page_content,
)
from app.curated.flow import compose
from app.curated.flow.settle.pack_board import pack_page
from app.curated.styles import load_style
from tests.curated_critic_fixture import COLS, FRAME, LEFT, page, picture, text
from tests.curated_fixture import EDITIONS, load_editions, load_facts


def _board_rules(**overrides) -> BoardRules:
    values = {
        "block_gap_px": 7,
        "band_gap_px": 18,
        "gutter_px": 16,
        "min_cell_w": 120,
        "max_band_cells": 5,
        "fill_weight": 3.0,
        "deviation_power": 2.0,
        "evenness_weight": 0.6,
    }
    values.update(overrides)
    return BoardRules(**values)


def _square_entries(count: int = 6) -> tuple[BoardEntry, ...]:
    return tuple(
        BoardEntry(item_id=f"i{n}", order=n, aspect=1.0, ceiling_w=300, blocks={120: 30, 616: 30})
        for n in range(1, count + 1)
    )


def test_board_bottom_and_air_include_the_block_gap() -> None:
    """The board's stated foot is the band foot, picture plus block gap plus words."""
    entries = _square_entries()
    rules = _board_rules(band_targets=(300,))
    plan = pack_page(entries, BoardBox(w=616, h=700), rules)
    assert plan.bottom_px == max(band.foot_px for band in plan.bands)
    assert plan.bottom_px == max(
        cell.y + cell.h_px + rules.block_gap_px + cell.block_h for cell in plan.cells
    )
    assert plan.bottom_px == 692

    short = _board_rules(band_targets=(195,))
    low = pack_page(entries, BoardBox(w=616, h=700), short)
    air = [one for one in low.reasons if one.code == "board.air"]
    assert air and air[0].params["bottom_px"] == low.bottom_px
    assert air[0].params["px"] == 700 - low.bottom_px


def test_column_fill_excludes_folio_and_clips_to_the_content_box() -> None:
    """The folio is furniture, not column ink, and a bleeder cannot fill past the box."""
    short = page(1, [text(COLS[0], 56, h=24)])
    folio = page(
        1,
        [
            text(COLS[0], 56, h=24),
            text(COLS[1], 56, h=48),
            text(LEFT, 1078, w=646, h=11, role="folio"),
        ],
    )
    content = page_content(FRAME, short)
    assert column_bottoms(FRAME, folio) == [80, 104]
    expected = (80 - content.y) / (content.bottom - content.y)
    assert fill_of([folio], FRAME)[0] == pytest.approx(expected, abs=0.001)

    bleeding = page(
        1,
        [
            text(COLS[0], 56, h=24),
            picture(COLS[1], 900, w=306, h=200),
        ],
    )
    assert column_bottoms(FRAME, bleeding) == [80, content.bottom]


def test_measured_slack_uses_the_flow_foot_on_the_phone_frame() -> None:
    """The phone's flow stops at the frame's bottom margin, not inside the folio band."""
    style = load_style("magazine")
    phone = next(one for one in style.frames if one.frame_id == "phone")
    page_one = page(
        1,
        [
            text(phone.margin_left_px, phone.margin_top_px, h=24),
            text(phone.margin_left_px, 815, w=94, h=11, role="folio"),
        ],
    )
    assert measured_slack(phone, page_one) == phone.height_px - phone.margin_bottom_px - 84


@pytest.mark.parametrize(
    ("edition", "frame_id"),
    [("morning", "a4"), ("watching", "phone"), ("reading", "phone")],
)
def test_every_composed_page_records_the_slack_the_critic_measures(
    edition: str, frame_id: str
) -> None:
    """No page's recorded foot may disagree with the flow geometry the judge measures."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    plan_ed = next(one for one in load_editions() if one.edition_id == EDITIONS[edition])
    facts = load_facts()
    plan = compose(style=style, plan=plan_ed, facts=facts, frame_id=frame_id)
    wrong = [
        (one.n, one.role, one.section, one.slack_px, measured_slack(frame, one))
        for one in plan.pages
        if one.slack_px != measured_slack(frame, one)
    ]
    assert not wrong, wrong
    ctx = Context.of(plan, plan_ed, facts, style)
    assert not [row for row in RULES["slack"](ctx) if row.code == "slack.record"]
