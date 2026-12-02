"""The proof sheet: a desk of pictures continues as strips of film, not as a list.

The falsifier for ADR-0114's rung and D137's form. A desk row states `sheet: true` and its
pages after the opener become a photographer's proof sheet: the desk's own stills as strips,
one frame pulled as a darkroom print, and no list numbers at all — so the numbered list can
never print a gap. The fixture adds a second sheet desk to the house style: if the page needs
one Python line that names a desk, these tests fail.

Red at the base: `DeskRecord` has no `sheet`, `proof_sheet` does not exist, and the desk's
remainder prints as numbered rows on every page it owns.
"""

from __future__ import annotations

import copy
from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import Length
from app.curated.contracts.minutes import format_minutes
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Style
from app.curated.editor.plan import make_plan
from app.curated.flow.book import cuts_for
from app.curated.flow.continuation import with_continuation
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, legacy_picture

#: A second desk of pictures: the house row's five values plus the sheet, and nothing else.
CLIPS_DESK = {
    "id": "clips",
    "name": "Clips",
    "format": "watch_channels",
    "position": 8,
    "claim": [{"path": "facts.kind", "op": "eq", "value": "video"}],
    "code": "desk.kind",
    "stock": True,
    "look": "watch",
    "section": "clips",
    "continuation": True,
    "plane": "plane.watch",
}

#: The same desk of pictures, but its remainder is a wall sized by running time.
WALLED_DESK = {
    **CLIPS_DESK,
    "form": "wall",
    "wall": {
        "weight": "facts.length",
        "floor_px": {"a4": 160, "phone": 120},
        "mullion_px": 3,
    },
}

#: One 320x180 mqdefault still: the size every warm-cache YouTube still states.
STILL = {
    "url": "https://i.ytimg.com/vi/fixture/mqdefault.jpg",
    "kind": "video still",
    "px_w": 320,
    "px_h": 180,
}


def _style(sheet: bool = True) -> Style:
    """The house style plus a Clips desk, which prints a sheet only when its row says so."""
    document = copy.deepcopy(style_document())
    desk = dict(CLIPS_DESK)
    if sheet:
        desk["form"] = "film"
    document["desks"].append(desk)
    return Style.model_validate(document)


def _videos(count: int) -> list[Any]:
    """`count` videos of one desk, each with a stated length and a 320x180 still."""
    out = []
    for index in range(count):
        item = facts(
            f"v{index}",
            kind="video",
            title=f"Frame {index} of the tape, a title long enough to wrap",
            minutes=3 + index,
            source="src1",
            creator=f"Channel {index % 3}",
            outlet="YouTube",
        )
        out.append(item.model_copy(update={"picture": legacy_picture(**STILL)}))
    return out


def _desk_page(n: int, ids: list[str], section: str = "clips") -> Page:
    """A page the desk owns, its rows named by the desk the way the program names them."""
    primitives = []
    top = 120
    for item_id in ids:
        primitives.append(
            Primitive(
                type="text",
                role="title",
                x_px=132,
                y_px=top,
                w_px=400,
                h_px=18,
                size_px=16,
                cut="fraunces-600-opsz44",
                lines=[TextLine(text="A list row", width_px=120)],
                item_id=item_id,
                group_id=f"rundown:desk:clips:{item_id}",
            )
        )
        top += 52
    return Page(n=n, role="body", section=section, stock=False, slack_px=0, primitives=primitives)


def _continued(items: list[Any], *, first: int, tail: int, style: Style):
    """A two-page paper whose second page holds `tail` of the desk's rows, then continued."""
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    facts_by_id = {item.item_id: item for item in items}
    base = compose_plans(style=style, editorial=plan, facts=facts_by_id).lead_frame
    desk = next(one for one in plan.desks if one.desk_id == "clips")
    page_one = _desk_page(1, desk.item_ids[:first])
    page_two = _desk_page(2, desk.item_ids[first : first + tail])
    frame = next(one for one in style.frames if one.frame_id == "a4")
    seeded = base.model_copy(update={"pages": [page_one, page_two]})
    return with_continuation(seeded, plan, facts_by_id, style, frame), plan


def test_a_sheet_desk_prints_strips_and_no_numbered_rows() -> None:
    """The desk's second page becomes the proof sheet: stills, no list numbers, no gaps."""
    style = _style()
    drawn, plan = _continued(_videos(8), first=2, tail=6, style=style)
    desk = next(one for one in plan.desks if one.desk_id == "clips")
    assert len(desk.item_ids) == 8
    sheet_page = drawn.pages[1]
    pictures = [one for one in sheet_page.primitives if one.type == "picture"]
    assert len(pictures) >= 3, "the second page printed no strips"
    # No list numbers: the sheet numbers frames in its edge print, and no primitive is a
    # bare two-digit numeral standing alone in a list's number column.
    words = [line.text.strip() for one in sheet_page.primitives for line in (one.lines or ())]
    assert not [one for one in words if one.isdigit() and len(one) == 2]
    codes = [one.code for one in drawn.findings]
    assert "sheet.print" in codes and "sheet.band" in codes


def test_a_sheet_still_is_never_enlarged_past_its_pixels() -> None:
    """Every frame on the sheet draws inside its own still, so no picture is an upscale."""
    style = _style()
    drawn, _plan = _continued(_videos(8), first=2, tail=6, style=style)
    scales = [
        one.picture_scale
        for page in drawn.pages
        for one in page.primitives
        if one.type == "picture" and one.picture_scale is not None
    ]
    assert scales
    over = [one.factor for one in scales if one.factor is not None and one.factor > 1.0]
    assert over == [], f"a still printed at {over}x its own pixels"


def test_a_desk_that_states_no_sheet_keeps_its_numbered_list() -> None:
    """The gate is the row: without `form: film` the desk's rows stand as they were."""
    style = _style(sheet=False)
    drawn, _plan = _continued(_videos(8), first=2, tail=6, style=style)
    assert not [one for one in drawn.findings if one.code == "sheet.print"]
    titles = [
        one.item_id
        for one in drawn.pages[1].primitives
        if one.type == "text" and one.role == "title"
    ]
    assert titles, "the list rows left the page and no sheet replaced them"


def test_a_short_last_strip_ends_on_unexposed_film_and_states_it() -> None:
    """A roll that does not fill its last strip says so; the empty cells are film base."""
    style = _style()
    drawn, _plan = _continued(_videos(6), first=2, tail=4, style=style)
    short = [one for one in drawn.findings if one.code == "sheet.short_strip"]
    assert short, [one.code for one in drawn.findings]
    cells, across = short[0].params["cells"], short[0].params["across"]
    assert isinstance(cells, int) and isinstance(across, int)
    assert cells < across
    bands = [
        one
        for one in drawn.pages[1].primitives
        if one.type == "rule" and one.tone == "ink" and one.w_px > 600
    ]
    assert bands, "no film base on the sheet"


def test_a_sheet_page_prints_only_its_own_desk_s_items() -> None:
    """A desk page refuses an item of another desk (the foreign-row falsifier, generalised)."""
    style = _style()
    items = _videos(8)
    drawn, plan = _continued(items, first=2, tail=6, style=style)
    owned = {one.desk_id: set(one.item_ids) for one in plan.desks}
    for page in drawn.pages:
        if not page.desk:
            continue
        foreign = [
            one.item_id
            for one in page.primitives
            if one.item_id and one.item_id not in owned[page.desk]
        ]
        assert foreign == [], f"page {page.n} prints {foreign}"


def test_the_sheet_s_tape_is_the_sum_of_stated_minutes() -> None:
    """The kicker's running time is the frames' own stated time, never a counted guess."""
    style = _style()
    items = _videos(5)
    drawn, _plan = _continued(items, first=2, tail=3, style=style)
    words = " ".join(line.text for one in drawn.pages[1].primitives for line in (one.lines or ()))
    stated = sum(
        int(one.length.value)
        for one in items[2:]
        if one.length is not None and one.length.source == "stated"
    )
    assert format_minutes(stated) in words or f"{stated} min" in words


def test_the_edge_print_states_the_source_s_own_second() -> None:
    """A source that states 36:46 prints 36:46 on the frame's edge, not a rounded minute (G25).

    The owner's reference: a film's edge print reads `36:46`, and the YouTube desk's said
    `37 MIN` for the same 2206 seconds. The second is the source's own statement.
    """
    style = _style()
    items = _videos(5)
    film = items[-1].model_copy(
        update={"length": Length(value=37, unit="watch", source="stated", seconds=36 * 60 + 46)}
    )
    items = [*items[:-1], film]
    drawn, _plan = _continued(items, first=2, tail=3, style=style)
    words = " ".join(line.text for one in drawn.pages[1].primitives for line in (one.lines or ()))
    assert "36:46" in words
    # Positive control: the frame is on this page, so the words above are its edge print.
    assert film.item_id in {one.item_id for one in drawn.pages[1].primitives}


def test_a_frame_that_states_only_minutes_keeps_its_minute_line() -> None:
    """A version fetched before the source stated seconds prints the minute it states."""
    style = _style()
    items = _videos(5)
    film = items[-1].model_copy(update={"length": Length(value=37, unit="watch", source="stated")})
    items = [*items[:-1], film]
    drawn, _plan = _continued(items, first=2, tail=3, style=style)
    words = " ".join(line.text for one in drawn.pages[1].primitives for line in (one.lines or ()))
    assert "37 MIN" in words
    assert "36:46" not in words


def test_the_house_style_states_a_form_on_the_desk_that_prints_it() -> None:
    """The real style states a form row on a desk with a plane: film today, wall when it prints."""
    house = load_style()
    formed = [one for one in house.desks if one.form != "list"]
    assert len(formed) == 1
    assert formed[0].plane is not None
    assert formed[0].form in ("film", "wall")


def test_a_sheet_desk_with_no_second_page_changes_nothing() -> None:
    """A desk that fits its one page prints no sheet and states nothing about one."""
    style = _style()
    items = _videos(3)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    facts_by_id = {item.item_id: item for item in items}
    base = compose_plans(style=style, editorial=plan, facts=facts_by_id).lead_frame
    desk = next(one for one in plan.desks if one.desk_id == "clips")
    seeded = base.model_copy(update={"pages": [_desk_page(1, desk.item_ids)]})
    frame = next(one for one in style.frames if one.frame_id == "a4")
    drawn = with_continuation(seeded, plan, facts_by_id, style, frame)
    assert not [one for one in drawn.findings if one.code.startswith("sheet.")]


_ = DeskPlan  # the plan's own type, named so the import is used by the annotations above


def test_a_display_title_s_lines_fit_the_box_they_print_in() -> None:
    """The falsifier that catches a clip: a line's TRUE drawn width against its own box.

    The page's boxes can all lie inside the measure while a line overflows its box, because the
    block measurer clamps a recorded width to the measure (`form_primitives._lines`). So the test
    measures with the reader's own metrics and fails on the 1 Dec title, which clipped at the
    right edge under a green box test.
    """
    from app.curated.flow.feature_page import _fitted_lines
    from app.curated.flow.form_primitives import _cut
    from app.curated.typeset import break_lines

    # The night's own title, curly quotes and all: the face must set it as the source printed it.
    title = "‘I've been in pain for years, but dentists won't touch my Turkey teeth’"  # noqa: RUF001
    cut = load_style().types["feature-title"].cut
    measure = 646
    for size in (132, 90, 60, 40):
        rows = break_lines(title, _cut(cut), size, measure)
        widest = max(round(one.width_px) for one in rows)
        fitted = _fitted_lines(title, measure, size, cut, limit=3)
        assert max(one.width_px for one in fitted) == widest or len(fitted) < len(rows)


def test_a_page_procedure_s_primitives_lie_inside_the_page() -> None:
    """The falsifier for the coordinate contract: no part of a drawn page leaves the page.

    A page procedure draws in page space and `page_parts` converts to the content box in one
    place; this is the cheap, permanent guard that a conversion bug shows on a plain pytest run
    instead of on a screenshot (the 1 Dec feature page was shifted by the left margin).
    """
    from app.curated.flow.page_parts import parts_of

    primitives = [
        Primitive(
            type="text",
            role="title",
            x_px=0,
            y_px=0,
            w_px=794,
            h_px=20,
            size_px=16,
            cut="fraunces-600-opsz44",
            lines=[TextLine(text="A bleed title", width_px=700)],
        ),
        Primitive(type="rule", role="rule", x_px=74, y_px=40, w_px=646, h_px=1, tone="ink"),
    ]
    parts = parts_of(primitives, origin_x=74)
    assert [one.x_px for one in parts] == [-74, 0]
    assert all(one.x_px + one.w_px <= 794 - 74 for one in parts)


def test_the_wall_reaches_a_page_of_the_paper() -> None:
    """The wall's falsifier, first: a desk that states a wall prints a page of screens.

    Measured before the fix: the wall draws (30 primitives, 6 screens on 1 Dec) and the pour
    prints them (9 wall primitives on the first candidate), yet the plan the reader gets has
    none — the candidate the paper finally keeps is composed without the desk's new sections.
    This test is the bar's red line and it runs on a fixture, so it costs a second, not a corpus.
    """
    document = copy.deepcopy(style_document())
    document["desks"].append(dict(WALLED_DESK))
    walled = Style.model_validate(document)
    items = _videos(8)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=walled
    )
    facts_by_id = {item.item_id: item for item in items}
    from app.services.curated_compose import compose_plans

    paper = compose_plans(style=walled, editorial=plan, facts=facts_by_id).lead_frame
    walls = [
        page.n
        for page in paper.pages
        for one in page.primitives
        if "wall:" in str(one.group_id or "")
    ]
    assert walls, "a desk that states a wall prints no page of screens"


def _sharpened(count: int) -> list[Any]:
    """`count` videos whose stills measure a different sharpness, so rank and art disagree."""
    sharpness = {0: 0.6, 1: 1.0, 2: 0.2}
    sharpness.update(dict.fromkeys(range(3, count), 0.5))
    items = _videos(count)
    return [
        one.model_copy(
            update={
                "picture": legacy_picture(**{**STILL, "sharpness": sharpness.get(index, 0.5)}),
            }
        )
        for index, one in enumerate(items)
    ]


def _direct_sheet(items: list[Any], style: Style):
    """The sheet's own print, pulled by its own strength: the branch a `pulled` roll skips."""
    from app.curated.contracts.form_route import FormTokenValues
    from app.curated.flow.proof_sheet import proof_sheet

    frame = next(one for one in style.frames if one.frame_id == "a4")
    return proof_sheet(
        style,
        {one.item_id: one for one in items},
        [one.item_id for one in items],
        head=True,
        pulled=None,
        frame=frame,
        token=FormTokenValues(),
        cuts=cuts_for(style),
        top=frame.margin_top_px + 40,
        foot=frame.height_px - frame.margin_bottom_px,
        first_number=1,
    )


def test_the_sheet_pins_the_shared_strength_weights_it_calls(monkeypatch) -> None:
    """The sheet and the desk page share one strength measure; the sheet states its own weights.

    Two facts, both needed. First the fixture is sensitive: called with the desk's *defaults*
    changed to 0.5/0.5, the shared measure picks `v0` where 0.6/0.4 picks `v1` — so a sheet that
    trusted the defaults would move. Second, with those defaults changed, the sheet's own print
    (the direct, non-pulled branch) still picks `v1` at 0.8, because its call states both weights.
    Neither the composer's roll nor any live crown uses this branch today (the page always passes
    `pulled`): this pins the call, not a printed page.
    """
    from app.curated.flow import feature_page
    from app.curated.flow import proof_sheet as sheet_module

    items = _sharpened(3)
    style = _style()
    # The fixture states the disagreement before anything is patched.
    winner, fields = feature_page.strongest(items)
    assert (winner.item_id, fields["score"]) == ("v1", 0.8)
    # The desk's defaults move the shared measure: the fixture can see the difference.
    monkeypatch.setattr(
        feature_page.strongest,
        "__kwdefaults__",
        {"sharpness_weight": 0.5, "rank_weight": 0.5},
    )
    moved, moved_fields = feature_page.strongest(items)
    assert (moved.item_id, moved_fields["score"]) == ("v0", 0.8), "the defaults decide here"

    # The sheet's call states its own weights, and `proof_sheet` holds its own binding: the spy
    # is installed on THAT name, so a monkeypatch of `feature_page.strongest` cannot hide it.
    seen: list[dict[str, float]] = []
    plain = feature_page.strongest

    def spy(items, **kwargs):
        seen.append(kwargs)
        return plain(items, **kwargs)

    monkeypatch.setattr(sheet_module, "strongest", spy)
    sheet = _direct_sheet(items, style)
    assert sheet is not None and sheet.printed
    printed = next(one for one in sheet.reasons if one.code == "sheet.print")
    assert printed.params.get("item") == "v1", "the sheet's own weights still choose the art"
    assert printed.params.get("score") == 0.8
    assert seen and seen[0] == {"sharpness_weight": 0.6, "rank_weight": 0.4}, seen


def test_the_kicker_box_rounds_a_half_label_half_up() -> None:
    """A 10.5 px label's kicker is 17 px tall, not 16: a box edge follows `write._pixel`.

    The label role states 10.5 on the phone and 13.5 on some A4 cells; the kicker's box is the
    size plus 6 px of air. `round(16.5)` is 16 (banker's rounding), and the paper's own rule for
    a coordinate is `int(v + 0.5)` — the same rule `write._pixel` states for every box.
    """
    from app.curated.contracts.form_route import FormTokenValues
    from app.curated.flow.proof_sheet import _kicker

    style = _style()
    label = style.types["label"].model_copy(update={"size_px": 10.5, "line_px": 13.5})
    half = style.model_copy(update={"types": {**style.types, "label": label}})
    frame = next(one for one in half.frames if one.frame_id == "a4")
    kicker = _kicker(half, _videos(2), frame=frame, token=FormTokenValues(), count=2)
    assert kicker.size_px == 10.5
    assert kicker.h_px == 17
