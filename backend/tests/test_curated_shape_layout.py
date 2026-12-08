"""Falsifiers for the page-shape solve: the rows, the overlays, and the room they take."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from app.curated.contracts.block_language import Block, Primitive
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry
from app.curated.dev.review import one_day_edition
from app.curated.editor.plan import make_plan
from app.curated.flow import compose
from app.curated.flow.shape_layout import solve
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, legacy_picture
from tests.test_curated_editor_corpus import CORPUS, requires_corpus


def _region(region_id: str, height: dict[str, object], **slots: object) -> Primitive:
    return Primitive.model_validate(
        {
            "type": "region",
            "id": region_id,
            "height": height,
            "children": [{"type": "text", "style": "title"}],
            **slots,
        }
    )


def test_an_overlay_row_takes_no_room_and_is_solved_last() -> None:
    """A crossing mass is drawn over the page, so it never shortens the rows beneath it.

    r7's numeral starts inside the hero and its ink falls past the hero's foot; the row
    that carries it must not push the bands down, and it must be placed after them.
    """
    rows = solve(
        [
            _region("figure", {"native": True}),
            _region("numeral", {"native": True}, overlay=True),
            _region("title", {"native": True}),
        ],
        (0, 0, 794, 1043),
        0,
        {0: 563, 1: 300, 2: 72},
        [],
        frame_id="a4",
    )
    assert [row.region.id for row in rows] == ["figure", "title"]
    assert [row.y_px for row in rows] == [0, 563]
    assert rows[1].y_px + rows[1].h_px == 635


def test_a_short_page_states_its_air_and_a_share_takes_the_rest() -> None:
    """The solve's two rules: air with no fill region is a stated reason, a fill takes it."""
    findings: list = []
    rows = solve(
        [_region("a", {"native": True}), _region("b", {"native": True})],
        (0, 0, 794, 1043),
        0,
        {0: 400, 1: 200},
        findings,
        frame_id="a4",
    )
    assert [row.h_px for row in rows] == [400, 200]
    assert findings and findings[0].code == "fit.shape_short"
    assert findings[0].params["px"] == 443

    rows = solve(
        [_region("a", {"native": True}), _region("b", {"fill": 1})],
        (0, 0, 794, 1043),
        0,
        {0: 400, 1: 0},
        [],
        frame_id="a4",
    )
    assert rows[1].h_px == 643


def test_a_row_centres_its_children_on_its_own_optical_centre() -> None:
    """`align_items: center` divides the spare height above and below the row's mass.

    The Anime diptych's wall left ~200 px of dead air under the running head and none
    under the plates (`review/progress-2026-12-01-eve/anime-now.png`): a row could hang
    from its foot or its top, so all the spare stood at one edge. The two shows' plates
    now share one optical centre, and each of the two fields takes half the spare.
    """
    from app.curated.flow.block_layout import render_primitives
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.book import cuts_for

    style = load_style()
    row = Primitive.model_validate(
        {
            "type": "row",
            "shares": [0, 0],
            "gap_px": 10,
            "align_items": "center",
            "children": [
                {"type": "text", "style": "diptych.title", "text": "One"},
                {"type": "text", "style": "diptych.flag", "text": "Two"},
            ],
        }
    )
    height = 300
    parts = render_primitives(
        style, [row], BlockContext(values={}), 500, cuts_for(style), box=(0, 0, 500, height)
    ).parts
    centres = {part.y_px + part.height_px / 2 for part in parts}
    assert len(centres) == 1, f"the row's children share no centre: {sorted(centres)}"
    assert centres == {height / 2}, centres
    assert min(part.y_px for part in parts) > 0, "the spare still stands all above the mass"


def test_a_display_cell_walks_its_fit_ladder_until_the_title_fits() -> None:
    """r7's marquee title steps down a ladder instead of being cut or overflowing.

    The cell states `sizes` and a line cap; the compiler keeps the first size whose words
    fit the cap at the box's measure. A long title at the first rung takes more lines than
    the cap, so it lands on a smaller rung — measured, not guessed.
    """
    from app.curated.contracts.style import TypeSpec
    from app.curated.flow.block_layout import render
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.book import cuts_for
    from app.curated.styles import load_style

    style = load_style()
    title = "The Apothecary Diaries Season 3"
    ladder = TypeSpec(
        cut="fraunces-600-opsz44",
        size_px=52,
        line_px=56,
        sizes=(52, 46, 40),
        lines=3,
    )
    style = style.model_copy(
        update={
            "types": {**style.types, "ladder-title": ladder},
            "blocks": {
                **style.blocks,
                "ladder-test": Block(
                    primitives=[Primitive(type="text", style="ladder-title", text=title)]
                ),
            },
        }
    )
    parts = render(style, "ladder-test", BlockContext(values={}), 317, cuts_for(style))
    assert parts, "the ladder dropped the title"
    part = parts[0]
    assert len(part.lines) <= 3
    assert part.size_px is not None and part.size_px < 52


def test_a_repeat_places_one_cell_per_entry_and_states_what_it_cannot_fit() -> None:
    """The marquee's bands: one cell per show, `max_rows` on this page, the rest stated.

    A repeat never paginates — it says `fit.repeat_overflow` with the count it could not
    stand, and each cell takes its own entry's words (no mode flag, no index arithmetic in
    the page).
    """
    from app.curated.flow.block_layout import render_primitives
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.book import cuts_for
    from app.curated.styles import load_style

    style = load_style()
    band = Primitive.model_validate(
        {
            "type": "stack",
            "children": [{"type": "text", "style": "diptych.title", "text": "{entry.series}"}],
        }
    )
    repeat = Primitive.model_validate(
        {
            "type": "repeat",
            "cells": 1,
            "max_rows": 2,
            "row_gap_px": 10,
            "entry": 1,
            "children": [band],
        }
    )
    values = {
        0: {"entry.series": "Hero"},
        1: {"entry.series": "One"},
        2: {"entry.series": "Two"},
        3: {"entry.series": "Three"},
    }
    ctx = BlockContext(
        values=values[0],
        entry_count=4,
        entry_scope=lambda index: (values[index], None),
    )
    result = render_primitives(style, [repeat], ctx, 300, cuts_for(style))
    printed = [line.text for part in result.parts for line in part.lines]
    assert printed == ["One", "Two"], printed
    # The row pitch is the title role's own line (28 px) plus the band's 10 px row gap. The
    # line moved from 31 to 28 with `diptych.title` (B1b-3): a two-show title set at 29/31
    # left `The Apothecary Diaries Season / 3` alone on its second line, so the style sets it
    # at 26/28 and the same words hold one line (332 px of 356).
    assert [part.y_px for part in result.parts] == [0, 38]
    codes = [reason.code for reason in result.findings]
    assert codes == ["fit.repeat_overflow"], codes
    assert result.findings[0].params == {"rows": 3, "cells": 1, "unplaced": 1}


# --- the fit law -------------------------------------------------------------------------
#
# A shape that does not fit is refused before it is drawn, and the material falls to the
# next rung the style itself orders. These two tests are the law's falsifiers: the first
# holds the fallback, the second holds the absolute rule on the real two-show day.


def _pair() -> tuple[Any, ...]:
    """Two shows, each its own franchise: the count that selects a two-show rung."""
    return tuple(
        Entry(
            entry_id=f"anilist:{195516 + index}:09",
            series=f"Show {index + 1}",
            series_id=f"anilist:{195516 + index}",
            episode=9,
            airs_at=datetime(2026, 11, 10 + index, 14, 0, tzinfo=UTC),
            picture=legacy_picture(
                url=f"asset://anilist/{195516 + index}-cover.jpg",
                credit="AniList",
                px_w=230,
                px_h=326,
            ),
            studio="TOHO",
        )
        for index in range(2)
    )


def _two_show_plans(style: Any) -> Any:
    item = facts("i1", kind="video", title="Two shows", minutes=10, picture=False)
    item = item.model_copy(update={"shape": "programme", "entries": _pair()})
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}), cut_rule=HOUSE_RULE, style=style
    )
    return compose_plans(style=style, editorial=plan, facts={"i1": item}, frames=("a4", "phone"))


def _primitives(plans: Any, frame: str) -> list[Any]:
    return [one for page in plans.page_plans[frame].pages for one in page.primitives]


def _too_tall() -> Block:
    """A page shape that cannot fit any frame: two title lines clamped into 20 px."""
    return Block.model_validate(
        {
            "primitives": [
                {
                    "type": "regions",
                    "box": "art",
                    "children": [
                        {
                            "type": "region",
                            "id": "words",
                            "height": {"native": True, "max_px": 20},
                            "children": [
                                {
                                    "type": "stack",
                                    "children": [
                                        {
                                            "type": "text",
                                            "style": "diptych.title",
                                            "text": "{entry.series}",
                                        },
                                        {
                                            "type": "text",
                                            "style": "diptych.title",
                                            "text": "{entry.series}",
                                        },
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ]
        }
    )


def _refusing_style() -> Any:
    """The house style with rung 1 of the two-show route drawing a shape that cannot fit."""
    style = load_style()
    routes = tuple(
        route.model_copy(
            update={
                "rungs": tuple(
                    rung.model_copy(update={"composition": "test.too-tall"}) if index == 1 else rung
                    for index, rung in enumerate(route.rungs)
                )
            }
        )
        if route.route_id == "anime.grid"
        else route
        for route in style.form_routes
    )
    return style.model_copy(
        update={"form_routes": routes, "blocks": {**style.blocks, "test.too-tall": _too_tall()}}
    )


def test_a_shape_that_cannot_fit_refuses_itself_and_the_desk_falls_to_its_next_rung() -> None:
    """The law: refused before drawn, then the style's own next shape prints, and says so."""
    style = load_style()
    for frame in ("a4", "phone"):
        # Every refusal the real style states names the rung it refused and the rung it
        # fell to, so a reader can check the walk (the law's second half).
        for reason in _two_show_plans(style).page_plans[frame].findings:
            if reason.code == "fit.shape_refused":
                assert {"rung", "composition", "next_rung", "next_composition"} <= set(
                    reason.params
                ), reason.params

    refused = _two_show_plans(_refusing_style())
    for frame in ("a4", "phone"):
        plan = refused.page_plans[frame]
        reasons = [one for one in plan.findings if one.code == "fit.shape_refused"]
        assert len(reasons) == 1, [one.code for one in plan.findings]
        params = reasons[0].params
        assert params["rung"] == 1 and params["composition"] == "test.too-tall"
        assert params["next_rung"] == 2 and params["next_composition"] == "watch.p1"
        assert params["needed_px"] > params["room_px"]
        # The fallback printed a page, and nothing on it leaves the paper.
        printed = _primitives(refused, frame)
        assert printed, f"{frame}: the desk printed nothing after the refusal"
        width = next(one for one in style.frames if one.frame_id == frame).width_px
        height = next(one for one in style.frames if one.frame_id == frame).height_px
        outside = [
            one
            for one in printed
            if one.x_px < 0
            or one.y_px < 0
            or one.x_px + one.w_px > width
            or one.y_px + one.h_px > height
        ]
        assert not outside, [(one.role, one.x_px, one.y_px) for one in outside]


@requires_corpus
def test_no_primitive_leaves_the_page_on_the_real_two_show_day() -> None:
    """The absolute rule, on the day the nightly would print: nothing off the paper.

    The previous tip printed the Anime room's numerals 99 px past the foot and its titles
    below it; the census then found 36 primitives outside the page over the three real
    days (evidence/page-shapes/probes/page_census.py). This holds the same rule in CI.
    """
    nightly = CORPUS.parent / "nightly"
    if not nightly.is_dir():
        pytest.skip("the nightly corpus is not in this clone")
    day = one_day_edition("day-2026-12-01", directory=nightly, desks=True)
    style = load_style()
    facts_by_id = {item.item_id: item for item in day.pool}
    for frame in style.frames:
        plan = compose(style=style, plan=day.plan, facts=facts_by_id, frame_id=frame.frame_id)
        for page in plan.pages:
            for one in page.primitives:
                assert one.x_px >= 0 and one.y_px >= 0, (page.n, one.role, one.x_px, one.y_px)
                assert one.y_px + one.h_px <= frame.height_px, (
                    page.n,
                    one.role,
                    one.y_px + one.h_px,
                )
                assert one.x_px + one.w_px <= frame.width_px, (page.n, one.role)
        for reason in plan.findings:
            if reason.code == "fit.shape_refused":
                assert {"rung", "composition", "next_rung", "next_composition"} <= set(
                    reason.params
                ), reason.params


def test_a_vertical_run_stands_on_the_edge_it_names() -> None:
    """`align: right` is the layout's to honour for a vertical run: that is a spine.

    A horizontal part is drawn in a box as wide as its measure, so the reader aligns its lines
    inside that box. A vertical run is one glyph per line, so its box is its widest glyph and
    the reader has nothing to align: the composer must stand it at the edge it names. The
    two-show page's native title is a spine on the sheet's trailing edge, and before this rule
    it printed at the art's left inner edge, over the figure.
    """
    from app.curated.flow import cuts_for
    from app.curated.flow.block_layout import render_primitives
    from app.curated.flow.blocks import BlockContext

    style = load_style()
    words = "薬屋のひとりごと 第3期"
    drawn: dict[str, Any] = {}
    for align in ("left", "right"):
        node = Primitive.model_validate(
            {
                "type": "stack",
                "pad_px": [0, 12, 0, 0],
                "children": [
                    {
                        "type": "text",
                        "style": "diptych.spine",
                        "text": words,
                        "writing_mode": "vertical",
                        "align": align,
                    }
                ],
            }
        )
        result = render_primitives(style, [node], BlockContext(values={}), 200, cuts_for(style))
        assert len(result.parts) == 1, result.parts
        drawn[align] = result.parts[0]
    left, right = drawn["left"], drawn["right"]
    # One glyph per line, no wrapping: a spine is a run, not a paragraph.
    assert left.vertical and len(left.lines) == len(words.replace(" ", ""))
    assert left.x_px == 0
    # The right edge is the box's right minus the stack's pad; the run's own width is its glyph.
    assert right.x_px == 200 - 12 - right.w_px
    assert right.x_px > left.x_px


def _pair_with_a_premiere(episodes: tuple[int, int], style: Any = None, titles: Any = None) -> Any:
    """Two shows, each its own franchise, at the episodes the caller states.

    `titles` is the source's own title record, when the caller states one: the Anime diptych's
    spine prints only when `titles.native` exists (D128 Q1).
    """
    extra = {"titles": titles} if titles is not None else {}
    rows = tuple(
        Entry(
            entry_id=f"anilist:{195516 + index}:{episode:02d}",
            series=f"Show {index + 1}",
            **extra,
            series_id=f"anilist:{195516 + index}",
            episode=episode,
            of=12,
            airs_at=datetime(2026, 11, 10 + index, 14, 0, tzinfo=UTC),
            picture=legacy_picture(
                url=f"asset://anilist/{195516 + index}-cover.jpg",
                credit="AniList",
                px_w=230,
                px_h=326,
            ),
            studio="TOHO",
        )
        for index, episode in enumerate(episodes)
    )
    item = facts("i1", kind="video", title="Two shows", minutes=10, picture=False)
    item = item.model_copy(update={"shape": "programme", "entries": rows})
    loaded = style or load_style()
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}), cut_rule=HOUSE_RULE, style=loaded
    )
    return compose_plans(style=loaded, editorial=plan, facts={"i1": item}, frames=("a4",))


def _plate_widths(plans: Any) -> list[int]:
    """Every printed plate's width on the Anime page, in reading order.

    The page is the desk's own since ADR-0148: the Anime desk holds the anime form, so its
    pages state its section (`anime`), not the Watching section they print beside.
    """
    return [
        one.w_px
        for page in plans.page_plans["a4"].pages
        if page.desk == "anime"
        for one in page.primitives
        if one.type == "picture"
    ]


def _shape_reasons(plans: Any) -> list[Any]:
    return [
        reason
        for reason in plans.page_plans["a4"].findings
        if reason.code in ("shape.chosen", "shape.equal")
    ]


def test_a_premiere_night_prints_the_diptych_and_states_the_fact_that_did_not_separate() -> None:
    """The two-show rung withdrew its hero (manager, 1 Dec): no fact earns it until AF1.

    A premiere is the fact that once earned the hero plate. Until ADR-0114's candidates can
    state what a form needs, the pair prints as equals on every night, including a real
    premiere, and the page still says which fact separated none of its bands (D34's reason,
    not a silent fallback).
    """
    premiere = _pair_with_a_premiere((1, 7))
    reasons = _shape_reasons(premiere)
    assert [reason.code for reason in reasons] == ["shape.equal"], reasons
    assert reasons[0].params == {
        "composition": "watch.diptych",
        "fact": "entry.episode",
        "bands": 2,
        "separating": 0,
    }
    widths = _plate_widths(premiere)
    assert len(widths) == 2 and widths[0] == widths[1], widths


def test_an_absent_native_title_collapses_the_spines_strip() -> None:
    """A spine with no words leaves no strip: the whole poster prints, and the page says so.

    The diptych drew a 44 px scrim under the source's own title; on 30 Nov the fact is empty
    (`titles.native`), so the strip printed dark and blank (owner ruling D128 Q1). The plate
    now states which layer it uses: the spine and its scrim when the title exists, the whole
    poster when it does not, with `anime.native_absent` on the page.
    """
    plans = _pair_with_a_premiere((9, 9))
    primitives = next(
        page.primitives
        for page in plans.page_plans["a4"].pages
        if any(one.type == "picture" and one.role == "ground" for one in page.primitives)
    )
    pictures = [one for one in primitives if one.type == "picture" and one.role == "ground"]
    assert len(pictures) == 2, f"the diptych printed {len(pictures)} plates"
    # `plane_art` is the ground treatment that carries no strip and still allows the poster
    # its 1.6x width (`rules.json` picture_tolerances); `scrim` would draw the empty band.
    treatments = {one.picture_scale.treatment for one in pictures if one.picture_scale}
    assert treatments == {"plane_art"}, f"a blank strip still prints: {treatments}"
    codes = [reason.code for reason in plans.page_plans["a4"].findings]
    assert codes.count("anime.native_absent") == 2, codes


def test_a_stated_native_title_keeps_the_spine_and_its_scrim() -> None:
    """The other half of the rule: a title the source states keeps its strip and its type."""
    from app.curated.contracts.facts import EntryTitles

    plans = _pair_with_a_premiere((9, 9), titles=EntryTitles(native="薬屋のひとりごと"))
    primitives = next(
        page.primitives
        for page in plans.page_plans["a4"].pages
        if any(one.type == "picture" and one.role == "ground" for one in page.primitives)
    )
    treatments = {
        one.picture_scale.treatment
        for one in primitives
        if one.type == "picture" and one.role == "ground" and one.picture_scale
    }
    assert treatments == {"scrim"}, treatments
    words = " ".join(line.text for one in primitives for line in (one.lines or ())).replace(" ", "")
    assert "薬屋" in words, f"the spine's own words did not print: {words[:120]}"
    codes = [reason.code for reason in plans.page_plans["a4"].findings]
    assert "anime.native_absent" not in codes, codes


def test_a_rung_that_states_a_rule_still_earns_that_shape() -> None:
    """The chooser is data, still: a style that states a rule with a fact prints that shape.

    The rung withdrew its rule, not the mechanism (ADR-0114 brings the hero back as a
    candidate). This pins the walk: one band states the fact, so the shape prints and the
    reason names the band that earned it.
    """
    from app.curated.contracts.form_route import ShapeRule

    loaded = load_style()
    route = next(one for one in loaded.form_routes if one.route_id == "anime.grid")
    rungs = list(route.rungs)
    rule = ShapeRule.model_validate(
        {"composition": "watch.hero2", "when": [{"path": "entry.episode", "op": "eq", "value": 1}]}
    )
    rungs[1] = rungs[1].model_copy(update={"shapes": (rule,), "equal_fact": None})
    routes = [
        one.model_copy(update={"rungs": tuple(rungs)}) if one.route_id == "anime.grid" else one
        for one in loaded.form_routes
    ]
    # The desk states its own page composition since ADR-0148 (`page.atelier` first), and a
    # stated composition outranks the route's rung. Clear the desk's candidates so this test
    # measures the rung it patches, not the candidate the style now states.
    desks = [
        one.model_copy(update={"compositions": ()}) if one.id == "anime" else one
        for one in loaded.desks
    ]
    style = loaded.model_copy(update={"form_routes": tuple(routes), "desks": tuple(desks)})
    premiere = _pair_with_a_premiere((1, 7), style)
    reasons = _shape_reasons(premiere)
    assert [reason.code for reason in reasons] == ["shape.chosen"], reasons
    assert reasons[0].params["composition"] == "watch.hero2"
    assert reasons[0].params["band"] == "anilist:195516"
    widths = _plate_widths(premiere)
    assert widths and widths[0] > widths[1], widths


def test_a_shape_rule_states_the_fact_that_earns_it() -> None:
    """A rule with no fact would win always: that shape is the rung's own `composition`."""
    from pydantic import ValidationError

    from app.curated.contracts.form_route import RungSpec, ShapeRule

    with pytest.raises(ValidationError):
        ShapeRule.model_validate({"composition": "watch.hero2"})
    # A rung may not name its own equality default again as a rule, nor one shape twice.
    with pytest.raises(ValidationError):
        RungSpec.model_validate(
            {
                "min_entries": 2,
                "form": "anime.poster",
                "composition": "watch.diptych",
                "shapes": [
                    {
                        "composition": "watch.diptych",
                        "when": [{"path": "entry.episode", "op": "eq", "value": 1}],
                    }
                ],
            }
        )
    with pytest.raises(ValidationError):
        RungSpec.model_validate(
            {
                "min_entries": 2,
                "form": "anime.poster",
                "composition": "watch.diptych",
                "shapes": [
                    {
                        "composition": "watch.hero2",
                        "when": [{"path": "entry.episode", "op": "eq", "value": 1}],
                    },
                    {
                        "composition": "watch.hero2",
                        "when": [{"path": "entry.of", "op": "eq", "value": 1}],
                    },
                ],
            }
        )
