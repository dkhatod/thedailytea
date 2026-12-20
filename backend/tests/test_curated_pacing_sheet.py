"""Lawful pacing sheets: style rows, pure rest reads and a synthetic plate twin."""

from __future__ import annotations

from app.curated.contracts.page_plan import Page
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.breather import SECTION, arc, rest_item
from app.curated.flow.furniture.head import RUNNING_HEAD_GROUP, furnish_run
from app.curated.styles import load_style
from tests.beat_style import with_beat
from tests.curated_editor_fixtures import drawn_picture, edit, edition, facts
from tests.test_curated_pacing_flow import head_part, rows_state, text_state


def test_the_sheet_style_row_removes_the_head_on_a_lawful_sheet() -> None:
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    plan = edit(edition(facts("x", words=100)))
    by_id = {"x": facts("x", words=100)}
    page = Page(n=2, role="body", section="breather", slack_px=0)
    sheet = furnish_run(style, plan, by_id, cuts_for(style), frame, [page])
    plain_style = with_beat(style, sheet_sections=())
    plain = furnish_run(plain_style, plan, by_id, cuts_for(plain_style), frame, [page])
    assert not [part for part in sheet[0].primitives if part.group_id == RUNNING_HEAD_GROUP]
    assert [part for part in plain[0].primitives if part.group_id == RUNNING_HEAD_GROUP]


def test_the_sheet_style_row_composes_a_lawful_plate_about_the_middle() -> None:
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    item = facts("a", words=100).model_copy(
        update={
            "picture": drawn_picture(
                url="https://example.test/plate.jpg",
                kind="photograph",
                size=(1600, 1000),
            )
        }
    )
    cuts = cuts_for(style)
    page_px = (frame.content_px, frame.height_px - frame.margin_top_px - frame.margin_bottom_px)
    trim_px = (frame.width_px, frame.margin_left_px, frame.margin_top_px)
    sheet = rest_item(
        style,
        "a",
        item,
        cuts,
        width_px=frame.columns_px[0],
        type_scale=frame.type_scale,
        page_px=page_px,
        trim_px=trim_px,
    )
    plain_style = with_beat(style, sheet_sections=())
    plain = rest_item(
        plain_style,
        "a",
        item,
        cuts,
        width_px=frame.columns_px[0],
        type_scale=frame.type_scale,
        page_px=page_px,
        trim_px=trim_px,
    )
    sheet_picture = next(part for part in sheet.parts if part.type == "picture")
    plain_picture = next(part for part in plain.parts if part.type == "picture")
    assert sheet_picture.y_px > plain_picture.y_px
    assert sheet.height_px >= plain.height_px


def test_the_rest_never_marks_a_file_drawn() -> None:
    state, _a, _b = text_state(drawn_still=False, head_b=(head_part(),))
    result = arc(state)
    assert any(section.name == SECTION for section in result)
    assert state.drawn == set()


def test_a_lawful_synthetic_plate_twin_splices_its_own_seam() -> None:
    state, original = rows_state()
    result = arc(state)
    ids = [section.section_id for section in result]
    assert ids == ["cover", "left-1", "left-2", SECTION, "right-1", "right-2"]
    assert result[3].items[0].group_id == "air:a1"
    assert result[4].starts_page is True
    assert [section.section_id for section in state.sections] == [
        section.section_id for section in original
    ]
