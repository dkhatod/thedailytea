"""Witnesses for PR #461 followup-8: blind 461-7 blockers and majors.

Every test names the reader's outcome, not a page nudge:
- F-001/F-002/F-006: every gallery tile, the short-clips strip included, prints its title and
  channel kicker at the readable floor; a long title is cut only with an explicit ellipsis.
- F-003: a preview grid with an incomplete last row fills the measure and the page room; no
  lower-right column hole is left.
- F-004/F-008: a one-cell band on a two-column page spans the measure; a picture zone that
  fell back to a brief row may span too, so no half-page hole is left.
- F-005: two cells with one source-supplied standfirst print it once, keeping both headlines.
- F-007: the short column of a suite row stands balanced against the tall lead.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import cuts_for
from app.curated.flow.compose_page import PageFiller
from app.curated.flow.exhibit import Exhibit
from app.curated.flow.makeup_row import preview_grid
from app.curated.flow.page_templates import TEMPLATES, by_name
from app.curated.flow.suite_row import suite_head
from app.curated.flow.wall import wall
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import stated_picture
from tests.wall_fixtures import FORM_DESK, videos, walled_style

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")
PHONE = next(one for one in STYLE.frames if one.frame_id == "phone")


def _title_and_kicker(parts: list[Any]) -> tuple[dict[str, list], dict[str, list]]:
    titles: dict[str, list] = {}
    kickers: dict[str, list] = {}
    for one in parts:
        gid = str(one.group_id or "")
        if not gid.startswith(("wall:", "wall.strip:")):
            continue
        if one.type != "text":
            continue
        joined = " ".join(line.text for line in one.lines or ())
        if one.role == "title":
            titles.setdefault(gid, []).append(one)
        elif "CH " in joined:
            kickers.setdefault(gid, []).append(one)
    return titles, kickers


def test_every_wall_gallery_tile_prints_title_and_kicker_including_the_strip() -> None:
    """F-001/F-002: all 11 tiles (8 wall cells + 3 strip frames) carry title and CH kicker."""
    style = walled_style(FORM_DESK)
    row = style.desk_row("clips")
    assert row is not None and row.wall is not None
    tape = videos(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])
    long_title = (
        "Couple\u2019s Creative DIY Renovation of a Small Amsterdam Apartment, 40sqm/431sqft"
    )
    tape = [
        one.model_copy(update={"title": long_title}) if index == 5 else one
        for index, one in enumerate(tape)
    ]
    drawn = wall(
        style,
        {one.item_id: one for one in tape},
        [one.item_id for one in tape],
        box=(22, 60, 346, 724),
        spec=row.wall,
        frame=PHONE,
    )
    pictures = [
        one
        for one in drawn.primitives
        if one.type == "picture" and str(one.group_id or "").startswith("wall")
    ]
    strip = [one for one in pictures if str(one.group_id or "").startswith("wall.strip:")]
    assert len(pictures) == 11, f"the wall drew {len(pictures)} tiles, not 11"
    assert strip, "the wall seated no strip frames to test"
    titles, kickers = _title_and_kicker(drawn.primitives)
    missing_title = [one.item_id for one in pictures if one.group_id not in titles]
    missing_kicker = [one.item_id for one in pictures if one.group_id not in kickers]
    assert not missing_title, f"{len(missing_title)} tiles print no title: {missing_title}"
    assert not missing_kicker, f"{len(missing_kicker)} tiles print no kicker: {missing_kicker}"
    for gid, parts in titles.items():
        assert any(
            one.size_px is not None
            and one.size_px >= 11
            and " ".join(line.text for line in one.lines or ()).strip()
            for one in parts
        ), gid
    long_gid = next((str(one.group_id) for one in pictures if one.item_id == tape[5].item_id), "")
    printed = " ".join(line.text for one in titles[long_gid] for line in one.lines or ())
    assert printed.strip()
    if long_title not in printed:
        assert printed.rstrip().endswith("…"), printed


def test_a_preview_grid_with_three_cells_fills_both_columns_and_the_page_room() -> None:
    """F-003: 3 previews in a 2-column grid never leave a lower-right column hole."""
    cuts = cuts_for(STYLE)
    ids = ["a", "b", "c"]
    pool = {}
    for index, identifier in enumerate(ids):
        item = facts(identifier, minutes=5, words=120, title=f"Preview title {index}")
        pool[item.item_id] = item.model_copy(
            update={"brief": f"A brief sentence for preview {index} with enough words to fill."}
        )
    grid = preview_grid(
        STYLE,
        cuts,
        pool,
        ids,
        [FRAME.content_px],
        grid=STYLE.body_cut.preview.model_copy(update={"rows": 2}),
        principal="preview",
        fill_px=300,
    )
    assert grid.height_px >= 300, f"the grid stayed {grid.height_px}px tall, not the 300px room"
    assert all(
        part.x_px >= 0 and part.x_px + part.w_px <= FRAME.content_px + 1 for part in grid.parts
    )
    third = [part for part in grid.parts if part.item_id == "c" and part.type == "text"]
    assert third, "the third preview printed no words"
    assert max(part.w_px for part in third) == FRAME.content_px, (
        f"the incomplete row stayed narrow: widths {sorted({p.w_px for p in third})}"
    )


def test_a_preview_grid_prints_a_repeated_source_standfirst_once() -> None:
    """F-005: two Platformer stories with one boilerplate brief print it once, titles kept."""
    cuts = cuts_for(STYLE)
    ids = ["a", "b"]
    pool = {}
    boiler = (
        "This is a column about AI. My fiancé works at Anthropic. "
        "See my full ethics disclosure here."
    )
    for index, identifier in enumerate(ids):
        item = facts(identifier, minutes=5, words=120, title=f"Distinct headline {index}")
        pool[item.item_id] = item.model_copy(update={"brief": boiler})
    grid = preview_grid(
        STYLE,
        cuts,
        pool,
        ids,
        [FRAME.content_px],
        grid=STYLE.body_cut.preview,
        principal="preview",
    )
    bodies = [
        " ".join(line.text for line in part.lines or ()).strip()
        for part in grid.parts
        if part.type == "text" and part.role == "body"
    ]
    assert bodies.count(boiler) == 1, (
        f"the standfirst printed {bodies.count(boiler)} times: {bodies}"
    )
    titles = [
        " ".join(line.text for line in part.lines or ())
        for part in grid.parts
        if part.type == "text" and part.role == "title"
    ]
    assert any("Distinct headline 0" in one for one in titles)
    assert any("Distinct headline 1" in one for one in titles)


def _filler(
    ids: list[str], *, template: str, pool: dict[str, Any], desk: str = "substack"
) -> PageFiller:
    return PageFiller(
        style=STYLE,
        cuts=cuts_for(STYLE),
        facts=pool,
        ids=tuple(ids),
        template=by_name(template) or TEMPLATES[0],
        content_px=FRAME.content_px,
        column_px=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
        desk_id=desk,
        line_px=FRAME.line_px,
        band_gap_px=STYLE.tokens.spacing_px[1],
    )


def test_a_one_cell_brief_band_on_a_two_column_page_spans_the_measure() -> None:
    """F-004: a solo story on a fresh two-column page takes the page measure, not one column."""
    item = facts("solo", minutes=5, words=120)
    pool = {item.item_id: item.model_copy(update={"brief": "One sentence brief."})}
    filler = _filler(["solo"], template="briefing_lead", pool=pool)
    page = filler.next(FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px)
    assert page is not None
    texts = [part for part in page.parts if part.type == "text" and part.item_id == "solo"]
    assert texts
    assert max(part.w_px for part in texts) == FRAME.content_px, (
        f"the solo story stayed in {sorted({part.w_px for part in texts})} px, "
        "not the 646 px measure"
    )


def test_a_picture_zone_fallen_back_to_a_brief_spans_when_it_stands_alone() -> None:
    """F-008: the last single fallback row spans the measure instead of leaving the right hole."""
    first = facts("i0", minutes=5, words=120, picture=True)
    rest = [facts(f"i{n}", minutes=5, words=120) for n in (1, 2, 3)]
    pool = {one.item_id: one for one in [first, *rest]}
    filler = _filler(["i0", "i1", "i2", "i3"], template="second_still", pool=pool)
    page = filler.next(FRAME.height_px - FRAME.margin_top_px - FRAME.margin_bottom_px)
    assert page is not None
    last = [part for part in page.parts if part.item_id == "i3" and part.type == "text"]
    assert last, "the last fallback story never printed"
    assert max(part.w_px for part in last) == FRAME.content_px, (
        f"the last fallback row stayed {sorted({p.w_px for p in last})} px wide"
    )


def test_a_suite_s_short_catalog_column_is_centered_against_the_tall_lead() -> None:
    """F-007: the sidebar column stands balanced, not top-heavy with a 200px hole below."""
    lead = facts("lead", minutes=5, words=120, title="A lead headline long enough to wrap twice")
    sub = facts("sub", minutes=5, words=120, title="The shorter story")
    lead = lead.model_copy(
        update={
            "picture": stated_picture(
                url="https://i.ytimg.com/vi/lead/hqdefault.jpg",
                kind="video still",
                capacity=PictureCapacity(px_w=1200, px_h=800),
            ),
            "brief": "A lead deck that fills a few lines of the lead column.",
        }
    )
    sub = sub.model_copy(
        update={
            "picture": stated_picture(
                url="https://i.ytimg.com/vi/sub/hqdefault.jpg",
                kind="video still",
                capacity=PictureCapacity(px_w=600, px_h=600),
            ),
            "brief": "A short standfirst.",
        }
    )
    assert lead.picture is not None and sub.picture is not None
    exhibit = Exhibit("creator", (lead.item_id, sub.item_id), (lead.picture, sub.picture))
    parts = suite_head(
        STYLE,
        cuts_for(STYLE),
        exhibit,
        {lead.item_id: lead, sub.item_id: sub},
        FRAME.content_px,
        desk_id="substack",
    )
    lead_parts = [part for part in parts if part.item_id == lead.item_id]
    sub_parts = [part for part in parts if part.item_id == sub.item_id]
    assert lead_parts and sub_parts
    lead_top = min(part.y_px for part in lead_parts)
    lead_bottom = max(part.y_px + part.height_px for part in lead_parts)
    sub_top = min(part.y_px for part in sub_parts)
    sub_bottom = max(part.y_px + part.height_px for part in sub_parts)
    assert lead_bottom - lead_top > sub_bottom - sub_top, "fixture did not make a tall lead"
    assert abs((lead_top + lead_bottom) / 2 - (sub_top + sub_bottom) / 2) <= 4, (
        f"the short sidebar is not balanced: lead {lead_top}-{lead_bottom}, "
        f"sub {sub_top}-{sub_bottom}"
    )
