"""The furniture pages: the cover, the contents, the end panel and the foot.

Page kit §5 fixes what each one holds and in what order; §7.6 fixes the three forms the
end panel may take. This test asks the pages for the facts those sections state, and for
the frame's own geometry: a page's primitives stay inside the content area, the cover is
the one page that breathes and prints on the stock, and the end panel takes the form the
room left allows.

There is no browser table for these pages yet: `block-heights-static.json` measures
`edition.html`, whose procedure draws no cover, contents or end panel. The heights below
are therefore the style's own (`height_of`), and the missing rig is recorded as a gap in
the design notes, not hidden here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.curated.flow.blocks import height_of, render
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture import (
    Panel,
    contents_page,
    cover_page,
    end_panel,
    foot,
)
from app.curated.flow.furniture.head import head, inset
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()
FRAME = STYLE.frames[0]


CUTS = cuts_for(STYLE)


def _plan(edition: str = "reading"):
    return next(p for p in load_editions() if p.edition_id == EDITIONS[edition])


def _cover(edition: str = "reading"):
    style = load_style()
    plan = _plan(edition)
    refs = dict.fromkeys(plan.order, 3)
    return cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs=refs)


def _contents(edition: str = "reading"):
    style = load_style()
    plan = _plan(edition)
    refs = {item_id: index + 3 for index, item_id in enumerate(plan.order)}
    return contents_page(style, plan, load_facts(), cuts_for(style), FRAME, refs=refs)


def test_the_cover_breathes_and_prints_on_the_stock() -> None:
    """The cover is the page that may breathe, and it sits on the stock colour (§7.7)."""
    page = _cover()
    assert page.role == "cover"
    assert page.air is True
    assert page.stock is True
    assert page.slack_px == 0


def test_the_cover_names_the_lead_once_and_lists_the_other_features() -> None:
    """The lead appears once on the cover; the list holds other features with their pages.

    A cover whose picture and lead take most of the page cannot list them all: the list
    stops at the foot and the page says so as a structured finding (page kit §5, §8).
    """
    page = _cover()
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    plan = _plan()
    lead = load_facts()[plan.lead]
    assert text.count(lead.title) == 1, "the lead is listed twice on the cover (§5)"
    others = [f.item_id for f in plan.features if f.item_id != plan.lead]
    listed = [item_id for item_id in others if load_facts()[item_id].title in text]
    assert listed == others[: len(listed)], "the list skips a feature"
    assert listed, "the cover lists no other feature"
    if len(listed) < min(len(others), 4):
        assert page.finding is not None
        assert page.finding.kind == "limit"
        assert page.finding.code == "fit.cover_list_cut"
        assert page.finding.params["listed"] == len(listed)
    else:
        assert page.finding is None


def test_the_cover_fills_its_page_without_leaving_one_gap() -> None:
    """Spare height is spread between the cover's parts, never left at the foot (§8)."""
    box = inset(STYLE, FRAME, "cover")
    page = _cover()
    bottom = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert bottom > box.bottom_px - 40
    assert bottom <= box.bottom_px


def test_every_furniture_primitive_stays_inside_its_page_s_inset() -> None:
    """Nothing a furniture page draws leaves its own inset (§9, frame)."""
    left = FRAME.margin_left_px
    right = FRAME.width_px - FRAME.margin_right_px
    for page, role in ((_cover(), "cover"), (_contents(), "contents"), (_end_page(400), "body")):
        box = inset(STYLE, FRAME, role)
        for primitive in page.primitives:
            assert primitive.x_px >= left, page.role
            assert primitive.x_px + primitive.w_px <= right, page.role
            assert primitive.y_px >= box.top_px, (page.role, primitive.y_px)
            assert primitive.y_px + primitive.h_px <= box.bottom_px, page.role


def test_the_contents_lists_every_feature_in_reading_order() -> None:
    """One row a feature, numbered in the plan's reading order, with its page (§5)."""
    page = _contents()
    plan = _plan()
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert "In this edition" in text
    numbers = [str(n) for n in range(1, len(plan.features) + 1)]
    for number in numbers:
        assert f"{number} " in text
    for item_id in plan.order:
        if any(f.item_id == item_id for f in plan.features):
            assert load_facts()[item_id].title in text


def test_the_end_panel_takes_the_form_the_room_allows() -> None:
    """Room for the name is `back`, room for the stack is `stack`, less is `band` (§7.6)."""
    style = load_style()
    end = style.pages.end
    assert _end(style, 600).form == "back"
    assert _end(style, (end.min_stack_px or 0) + 1).form == "stack"
    assert _end(style, (end.min_band_px or 0) + 1).form == "band"


def test_the_end_panel_names_the_three_computed_facts() -> None:
    """Longest, shortest and the totals are computed from the pool, never typed (§5)."""
    panel = _end_panel()
    text = " ".join(line.text for primitive in panel.primitives for line in primitive.lines)
    facts = load_facts()
    plan = _plan()
    pool = [
        *plan.order,
        *(item for group in plan.rundown for item in group.item_ids),
        *plan.coming_up,
    ]
    named = {item_id: facts[item_id] for item_id in pool if item_id in facts}
    longest = max(
        (item for item in named.values() if item.length),
        key=lambda i: i.length.value,  # type: ignore[union-attr]
    )
    shortest = min(
        (item for item in named.values() if item.length),
        key=lambda i: i.length.value,  # type: ignore[union-attr]
    )
    assert f"Longest {longest.title}," in text
    assert f"Shortest {shortest.title}," in text
    assert "In all " in text


def test_the_computed_lines_are_named_for_the_critic() -> None:
    """The three computed lines carry `numbers:<key>`, so a critic can tell them apart."""
    panel = _end_panel()
    named = {primitive.group_id for primitive in panel.primitives if primitive.group_id}
    assert named == {"numbers:longest", "numbers:shortest", "numbers:in_all"}


def test_the_foot_prints_the_paper_the_page_and_the_preset() -> None:
    """The folio: the paper's name, the page's number, the preset's name (§5)."""
    style = load_style()
    plan = _plan()
    primitives = foot(style, plan, FRAME, 7, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines)
    assert style.labels["paper.name"] in text
    assert " 7 " in f" {text} "
    assert plan.label in text
    bottom = FRAME.height_px - FRAME.margin_bottom_px
    assert all(primitive.y_px >= bottom for primitive in primitives)


def test_each_furniture_block_heights_are_the_style_s_own() -> None:
    """A furniture block's height is `height_of` of its parts, like any other block."""
    style = load_style()
    cuts = cuts_for(style)
    plan = _plan()
    facts = load_facts()
    lead = facts[plan.lead]
    ctx_values = {
        "paper.name": "The Daily Tea",
        "edition.date": plan.date.isoformat(),
        "edition.label": plan.label,
        "reader.name": plan.inputs.reader_name,
        "edition.statement": "3 features, 4 items in the rundown.",
        "edition.minutes": "72 minutes to read now",
        "item.title": lead.title,
        "item.creator": lead.creator.name,
        "item.deck": lead.deck or "",
        "item.length": "12 min read",
        "item.page": "3",
        "rundown.more": "4 more items",
        "rundown.page": "9",
        "rundown.groups": "To read 4 items",
    }
    for block in ("cover-head", "cover-lead", "cover-line", "cover-end", "contents-head"):
        from app.curated.flow.blocks import BlockContext

        parts = render(style, block, BlockContext(values=ctx_values), FRAME.content_px, cuts)
        assert parts, block
        assert height_of(parts) == max(part.y_px + part.height_px for part in parts)


def _end(style, room_px: int, edition: str | None = None) -> Panel:
    plan = _plan() if edition is None else _plan(edition)
    return end_panel(style, plan, load_facts(), cuts_for(style), FRAME, room_px=room_px)


def _end_panel() -> Panel:
    return _end(load_style(), 600)


def _end_page(room_px: int, edition: str | None = None):
    """The end panel as a page of its own, so the frame's bounds can be checked."""
    from app.curated.contracts.page_plan import Page

    panel = _end(load_style(), room_px, edition)
    return Page(
        n=9,
        role="body",
        section="end",
        stock=True,
        slack_px=0,
        primitives=list(panel.primitives),
    )


def test_the_coming_up_rows_are_named_rundown_rows() -> None:
    """Every item the Coming up list prints carries its id and the `ahead` group (§5).

    `edition.html` gives each row `data-rundown-id`, and `baseline.mjs` reads a page's
    `rundown` field from it. A row with no owner is read as a body item instead, so the
    browser's rundown list can never match.
    """
    for key in EDITIONS:
        plan = _plan(key)
        page = _end_page(600, key)
        named = {
            primitive.item_id
            for primitive in page.primitives
            if primitive.group_id == "rundown:ahead"
        }
        assert named == set(plan.coming_up), key
        body = {
            primitive.item_id
            for primitive in page.primitives
            if primitive.item_id and primitive.group_id != "rundown:ahead"
        }
        assert body == set(), (key, body)


def test_the_end_panel_is_the_height_the_browser_drew() -> None:
    """Every form, against the panel the browser measured with no height at all.

    `block-heights-static.json` now carries an `end-panel` row an edition: the panel's own
    height at the width `flow.js` measures it (598 px), with the form that edition's last
    page had room for. The drawn box is the page's room, so the record is the panel's need.

    The form is asserted exactly and the panels that print nothing but the band are exact
    (heavy's stack is 505 to the pixel); the rest sit within 3 px, because the browser's
    line boxes are 17.55 px (`13px/1.35`, edition.html `.nrow`) and 24.2 (`22px/1.1`, the
    band's end line) and a type role's line is whole pixels. The bound is that rounding, over
    the eight to ten lines a panel holds, and it is stated here rather than hidden in a
    tolerance: the parity test owns the page's foot, this test owns the panel's need.
    """
    style = load_style()
    facts = load_facts()
    cuts = cuts_for(style)
    end = style.pages.end
    rooms = {
        "band": end.min_band_px or 0,
        "stack": end.min_stack_px or 0,
        "back": end.min_back_px or 0,
    }
    wrong = []
    seen = 0
    for key, edition in EDITIONS.items():
        plan = next(p for p in load_editions() if p.edition_id == edition)
        for record in _end_panel_rows(key):
            seen += 1
            panel = end_panel(
                style, plan, facts, cuts, FRAME, room_px=rooms[record["form"]], w_px=record["w"]
            )
            assert panel.form == record["form"], f"{key}: {panel.form} != {record['form']}"
            if abs(panel.height_px - record["h"]) > 3:
                wrong.append(f"{key} {record['form']} {panel.height_px} != {record['h']}")
    assert seen == len(EDITIONS), "every edition prints one end panel"
    assert not wrong, f"{len(wrong)} end panels differ: {wrong[:4]}"


def _end_panel_rows(edition: str) -> list[dict[str, Any]]:
    table = json.loads(
        (
            Path(__file__).parent.parent.parent
            / "docs"
            / "mockups"
            / "curated-edition"
            / "block-heights-static.json"
        ).read_text()
    )
    return [record for record in table["editions"][edition] if record["kind"] == "end-panel"]


def test_the_page_inset_is_the_mockup_s_body_box() -> None:
    """magazine.html: the page body is 56..1019; a page with no running head runs to 1093.

    The style states both in `paper.json`: 56 down from the page's top edge, 104 and 30 up
    from its foot, which is `data-inset="56 74 104 74"` for a headed page and
    `"56 74 30 74"` for the cover (page kit §2, §5). The cover's 1037 px is the owner's room.
    """
    body = inset(STYLE, FRAME, "body")
    assert (body.top_px, body.bottom_px) == (56, 1019)
    assert body.height_px == 963
    cover = inset(STYLE, FRAME, "cover")
    assert (cover.top_px, cover.bottom_px) == (56, 1093)
    assert cover.height_px == 1037, "the owner's cover room"
    assert inset(STYLE, FRAME, "back-cover") == cover
    assert inset(STYLE, FRAME, "contents") == body, "the contents is a headed page"


def test_the_style_states_a_box_for_every_page_role() -> None:
    """The numbers are the style's, not the composer's arithmetic: all four are data."""
    for role in ("body", "contents", "cover", "back-cover"):
        assert role in FRAME.insets, role


def test_a_box_stated_as_data_wins_over_the_frame_s_margins() -> None:
    """`paper.json` answers, so a frame whose margins give other numbers still gets 56/1019.

    Falsifier: a composer that worked the box out from the margins again would answer
    200 - 51 and 1123 - 300 here instead of the stated numbers.
    """
    moved = FRAME.model_copy(update={"margin_top_px": 200, "margin_bottom_px": 300})
    body = inset(STYLE, moved, "body")
    assert (body.top_px, body.bottom_px) == (56, 1019)
    cover = inset(STYLE, moved, "cover")
    assert (cover.top_px, cover.bottom_px) == (56, 1093)
    assert inset(STYLE, moved, "back-cover") == cover, "a back cover is the cover's twin"
    assert inset(STYLE, moved, "contents") == body, "the contents is a headed page"


def test_a_frame_that_states_no_box_gets_the_mockup_s_from_its_margins() -> None:
    """A style written before the inset existed still composes: the margins give the box.

    The phone frame states none, so this is the path it takes (paper.json frames[1]).
    """
    bare = FRAME.model_copy(update={"insets": {}})
    body = inset(STYLE, bare, "body")
    assert (body.top_px, body.bottom_px) == (56, 1019)
    assert (inset(STYLE, bare, "cover").bottom_px) == 1093


def test_the_running_head_is_the_section_and_a_label_over_a_rule() -> None:
    """§2: the section's name at the left, one label at the right, and the rule under them.

    Its band is 51 px - edition.html's own arithmetic, "24 + 11 + 1 + 15 = 51" - so the flow
    starts at the frame's 107 and the head sits in the band above it.
    """
    plan = _plan()
    primitives = head(STYLE, plan, FRAME, section="To read", label="12 min read", cuts=CUTS)
    texts = [primitive for primitive in primitives if primitive.type == "text"]
    assert [line.text for primitive in texts for line in primitive.lines] == [
        "To read",
        "12 min read",
    ]
    assert texts[0].x_px == FRAME.margin_left_px
    assert texts[1].x_px > FRAME.margin_left_px
    assert texts[0].y_px == inset(STYLE, FRAME, "body").top_px
    rule = next(primitive for primitive in primitives if primitive.type == "rule")
    assert rule.y_px + rule.h_px + 15 == FRAME.margin_top_px, "the flow starts under the head"


def test_the_folio_names_the_paper_the_page_and_the_preset() -> None:
    """§2: the paper's name, the page's number and the preset's name, at the page's foot."""
    plan = _plan()
    primitives = foot(STYLE, plan, FRAME, 7, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines)
    assert STYLE.labels["paper.name"] in text
    assert "7" in text
    assert plan.label in text
    bottom = FRAME.height_px - 34
    for primitive in primitives:
        assert primitive.y_px + primitive.h_px <= bottom


def test_every_edition_s_cover_lists_every_other_feature() -> None:
    """The owner's rule: the cover lists them; the picture gives way, the list does not.

    magazine.html lists four and then says `All 8 features with their pages, page 2`; a short
    edition lists every other feature and prints no such line.
    """
    for key in EDITIONS:
        style = load_style()
        plan = _plan(key)
        facts = load_facts()
        page = cover_page(
            style, plan, facts, cuts_for(style), FRAME, refs=dict.fromkeys(plan.order, 3)
        )
        printed = {primitive.item_id for primitive in page.primitives if primitive.item_id}
        others = [feature.item_id for feature in plan.features if feature.item_id != plan.lead]
        listed = [item_id for item_id in others if item_id in printed]
        assert listed == others[: len(listed)], (key, "the list skips a feature")
        text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
        if len(others) > len(listed):
            assert f"All {len(plan.features)} features with their pages" in text, key
        assert page.finding is None, key


def test_a_tall_lead_picture_shrinks_rather_than_pushing_the_list_off() -> None:
    """§5a: a picture never passes the foot of the page; the cover's list is what stays."""
    style = load_style()
    plan = _plan("watching")
    facts = load_facts()
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs=dict.fromkeys(plan.order, 3))
    pictures = [primitive for primitive in page.primitives if primitive.type == "picture"]
    assert pictures, "watching's lead has key art"
    picture = pictures[0]
    box = inset(style, FRAME, "cover")
    assert picture.y_px + picture.h_px <= box.bottom_px
    assert picture.w_px <= FRAME.content_px, "the picture never grows past the content width"


def test_the_contents_fills_its_page() -> None:
    """The rows take the page's height: no empty lower half (§8, the cover's rule)."""
    page = _contents()
    box = inset(STYLE, FRAME, "contents")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest > box.bottom_px - 40, f"{deepest} of {box.bottom_px}"
    assert deepest <= box.bottom_px
    pages = [p for p in page.primitives if p.type == "text" and p.x_px > FRAME.margin_left_px + 500]
    assert pages, "the page number sits at the right of its row"
