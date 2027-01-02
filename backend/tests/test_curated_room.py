"""A followed topic prints as a room: the headline leads, breadth is a counted gauge (DK0554).

The wire's stories carry a title, a summary and the outlets that filed each one. The room form
negotiates with that material (ADR-0121): the lead's breadth picks the tier (how large the headline
sets), the page keeps the blocks that fit and says which it dropped. Each test states one rule:

- the `world` desk prints a room page, and the lead's gauge holds one tick per outlet;
- a busy night and a quiet night print different forms (headline size), by data;
- what cannot fit is dropped with a structured reason, never silently;
- a second desk prints a room by data alone (the second-consumer test).
"""

from __future__ import annotations

import itertools

from app.curated.contracts.desk_records import DeskComposition, PhotoSpec, RoomSpec
from app.curated.contracts.shapes import Coverage
from app.curated.flow import book, cuts_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts


def _room_of(composition: DeskComposition) -> RoomSpec:
    assert composition.room is not None
    return composition.room


def _photo_of(composition: DeskComposition) -> PhotoSpec:
    photo = _room_of(composition).photo
    assert photo is not None
    return photo


TITLES = (
    "Apple glasses are coming together",
    "Ikea launches a sculptural speaker",
    "Postgres extensions arrive in Go",
    "Nvidia faces a reckoning",
    "Google turns to Blue Origin for a rocket",
    "Ars staffers show off home offices",
    "Mercedes unveils a clever driving assist",
    "LG cuts the price of a budget OLED",
    "Air traffic control cannot handle a single shutdown",
    "Science needs a home at Ars",
    "Salon journalism is preserved at last",
    "Meta reconsiders its net zero goal",
    "China tightens export rules on robotics",
    "Cyber Monday deals soften the sting",
)
OUTLETS = ("Reuters", "AP", "BBC", "Al Jazeera", "The Guardian", "CNN", "NPR", "Bloomberg")


def _story(n: int, breadth: int, *, topic: str = "world"):
    one = facts(f"w{n:02d}", title=f"{TITLES[n % 14]}·{n}", source="wire", minutes=None, words=12)
    return one.model_copy(
        update={
            "topics": (topic,),
            "brief": f"A single plain sentence about what happened in the story numbered {n}.",
            "coverage": Coverage(outlets=OUTLETS[:breadth], position=n + 1),
        }
    )


def facts_title(item_id: str) -> str:
    return _story(int(item_id[1:]), 1).title


def _paper(style, breadths, *, topic: str = "world", desk: str = "world", frame_id: str = "a4"):
    pool = [_story(n, b, topic=topic) for n, b in enumerate(breadths)]
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    plan = edit(
        edition(lead, *pool, source_desks={"src1": "news", "wire": desk}),
        style=style,
    )
    facts_by_id = {one.item_id: one for one in (lead, *pool)}
    return book.compose(
        style=style, plan=plan, facts=facts_by_id, cuts=cuts_for(style), frame_id=frame_id
    )


def _room_pages(paper, desk: str = "world"):
    return [page for page in paper.pages if page.desk == desk]


def _texts(page):
    return [line.text for p in page.primitives if p.type == "text" for line in p.lines]


def test_the_world_desk_prints_a_room_and_its_gauge_counts_the_outlets() -> None:
    style = load_style()
    paper = _paper(style, [8, 5, 3, 2, 1])
    pages = _room_pages(paper)
    assert pages, "the world desk claims stories and must print a page"
    page = pages[0]
    assert any("Apple glasses" in text for text in _texts(page))
    gauge = [p for p in page.primitives if (p.group_id or "").endswith("room:gauge")]
    assert len(gauge) == 1
    assert len(gauge[0].shape) == 8, "one tick per outlet that filed the lead"


def _headline_px(page) -> float:
    return next(p.size_px for p in page.primitives if p.slot == "lead")


def test_a_busy_night_and_a_quiet_night_print_different_forms() -> None:
    """The lead's breadth picks the tier: the quiet night sets its headline larger."""
    style = load_style()
    busy = _room_pages(_paper(style, [8, 5, 3, 2]))[0]
    quiet = _room_pages(_paper(style, [2, 1, 1, 1]))[0]
    assert _headline_px(quiet) > _headline_px(busy)
    quiet_page = _room_pages(_paper(style, [2, 1, 1, 1]))[0]
    assert ("room.tier", "quiet") in {(r.code, r.params.get("tier")) for r in quiet_page.reasons}


def test_what_does_not_fit_is_dropped_with_a_reason_and_still_printed_as_a_row() -> None:
    style = load_style()
    breadths = [8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1]
    paper = _paper(style, breadths)
    cut = [
        one for page in _room_pages(paper) for one in page.reasons if one.code == "room.rows_cut"
    ]
    assert len(cut) == 1
    assert cut[0].params["more"] > 0
    assert cut[0].params["printed"] + cut[0].params["more"] == len(breadths) - 1
    # Nothing the desk claims is lost: the room seats what fits, the rows after it hold the rest.
    printed = {p.item_id for page in _room_pages(paper) for p in page.primitives if p.item_id}
    assert {f"w{n:02d}" for n in range(len(breadths))} <= printed


def test_a_second_desk_prints_a_room_by_data_alone() -> None:
    """The second-consumer test: another topic desk states a room, and no line names it."""
    style = load_style()
    world = next(one for one in style.desks if one.id == "world")
    tech = world.model_copy(
        update={
            "id": "tech",
            "name": "Tech",
            "position": 20,
            "claim": [world.claim[0].model_copy(update={"value": "tech"})],
        }
    )
    other = style.model_copy(update={"desks": (*style.desks, tech)})
    paper = _paper(other, [6, 4, 2], topic="tech", desk="tech")
    pages = _room_pages(paper, "tech")
    assert pages, "a desk that states a room prints one"
    assert any(text == "Tech" for text in _texts(pages[0]))
    assert not _room_pages(paper, "world")


def test_without_tiers_that_reach_the_lead_the_style_is_refused() -> None:
    """The parameter test: the tiers are the style's row, and a row that skips 0 is not a style."""
    import pytest
    from pydantic import ValidationError

    from app.curated.contracts.desk_records import RoomSpec

    with pytest.raises(ValidationError):
        RoomSpec.model_validate(
            {"tiers": [{"name": "busy", "min_weight": 8, "headline_type": "a", "row_type": "b"}]}
        )


def test_a_forms_reasons_ride_its_page() -> None:
    """GAP-51: a form's reasons are the page's own choices, so the page states them.

    A loose finding has no page, so the colophon could not say which sheet was lit how. The
    reasons ride `Page.reasons` (where the accent reasons already are), for every form.
    """
    paper = _paper(load_style(), [8, 5, 3, 2, 1])
    page = _room_pages(paper)[0]
    codes = {one.code for one in page.reasons}
    assert {"room.tier", "room.ground"} <= codes
    # Stated once: the page has them, the edition's loose findings do not repeat them.
    assert not {"room.tier", "room.ground"} & {one.code for one in paper.findings}


def test_the_colophon_states_the_room_s_reasons_by_page() -> None:
    """The colophon names the sheet and why: a row per layout reason the style has words for."""
    from app.curated.flow.colophon_facts import _accents, accents_of

    style = load_style()
    paper = _paper(style, [8, 5, 3, 2, 1])
    page = _room_pages(paper)[0]
    rows = _accents(style, accents_of(paper.pages))
    mine: list = []
    current = ""
    for row in rows:
        if row.label:
            current = row.label
        if current == f"p{page.n}":
            mine.append(row)
    assert [row.label for row in mine] == [f"p{page.n}"] + [""] * (len(mine) - 1), mine
    assert any("night" in row.value for row in mine), rows
    assert any("is the ground" in row.value for row in mine), rows
    # A layout reason with no words (the wall's) prints no row: words are the only gate.
    assert not any("room.rows_cut" in row.value for row in rows)


BREADTHS = [8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1]


def _ledger_page(paper):
    return next(
        page for page in paper.pages if any(one.code == "room.ledger" for one in page.reasons)
    )


def test_a_spilled_ledger_head_counts_the_stories_still_remaining() -> None:
    """issue-01: every continuation ledger page names how many stories remain, not its chunk."""
    style = load_style()
    paper = _paper(style, [8 if index == 0 else 2 for index in range(34)])
    labels = [
        " ".join(line.text for line in primitive.lines)
        for page in _room_pages(paper)
        for primitive in page.primitives
        if primitive.type == "text"
        and "more stor" in " ".join(line.text for line in primitive.lines)
    ]
    assert labels == ["28 more stories", "16 more stories", "8 more stories"]


def test_the_ledger_is_a_room_read_closely_in_daylight() -> None:
    """The stories the room cut print once, ranked on, on the paper, at a size that fills."""
    paper = _paper(load_style(), BREADTHS)
    room, ledger = _room_pages(paper)[0], _ledger_page(paper)
    assert ledger.n == room.n + 1 and room.stock and not ledger.stock
    seated = {p.item_id for p in room.primitives if p.item_id}
    rows = {p.item_id for p in ledger.primitives if p.item_id}
    assert rows and not rows & seated, "a story prints on both sheets"
    assert seated | rows == {f"w{n:02d}" for n in range(len(BREADTHS))}
    stated = next(one for one in ledger.reasons if one.code == "room.ledger")
    assert stated.params["fill"] >= 0.5, stated.params
    first = min(t for t in _texts(ledger) if t[:1].isdigit() and len(t) == 2)
    assert int(first) == len(seated) + 1, "the ledger does not rank on from the room"


def test_the_ledger_ink_is_a_parameter_and_a_second_desk_prints_one_by_data() -> None:
    """`ink: look` keeps the ledger on the room's dark stock; no engine line names the desk."""
    style = load_style()
    world = next(one for one in style.desks if one.id == "world")
    dark = world.model_copy(
        update={
            "compositions": tuple(
                one.model_copy(update={"room": _room_of(one).model_copy(update={"ink": "look"})})
                if one.name == "page.ledger"
                else one
                for one in world.compositions
            )
        }
    )
    other = style.model_copy(
        update={"desks": tuple(dark if one.id == "world" else one for one in style.desks)}
    )
    paper = _paper(other, BREADTHS)
    assert _ledger_page(paper).stock, "the parameter moved nothing"


def test_no_headline_is_cut_mid_sentence_and_a_cut_summary_says_so() -> None:
    """A title prints whole (the tier changes, not the words); a cut summary ends on an ellipsis."""
    paper = _paper(load_style(), BREADTHS)
    for page in (_room_pages(paper)[0], _ledger_page(paper)):
        for one in page.primitives:
            if one.role == "heading" and one.item_id:
                printed = "".join(line.text for line in one.lines).replace(" ", "")
                title = facts_title(one.item_id).replace(" ", "")
                assert printed == title, (page.n, one.item_id, printed, title)
            if one.role == "deck" and one.lines and one.lines[-1].text.endswith("…"):
                assert len(one.lines) <= 3


def test_a_limit_that_cuts_ends_on_an_ellipsis_that_fits() -> None:
    """The cut is stated in the text and the last line still fits its measure."""
    from app.curated.flow.form_primitives import _lines, _width

    text = "A single plain sentence about what happened in a story that runs on and on " * 4
    cut = "fraunces-600-opsz44"
    lines = _lines(text, 180, 16, cut, limit=2, ellipsis=True)
    assert len(lines) == 2 and lines[-1].text.endswith("…")
    assert _width(lines[-1].text, cut, 16) <= 180
    assert not _lines(text, 180, 16, cut, limit=2)[-1].text.endswith("…"), "default must not change"


def _photo_paper(picture, breadths=(8, 5, 3, 2, 1), *, style=None):
    """A paper whose lead cluster's story w00 states `picture` as its own."""
    style = style or load_style()
    items = [
        _story(n, b).model_copy(update={"picture": picture if n == 0 else None})
        for n, b in enumerate(breadths)
    ]
    plan = edit(edition(*items, source_desks={"wire": "world"}), style=style)
    return book.compose(
        style=style,
        plan=plan,
        facts={one.item_id: one for one in items},
        cuts=cuts_for(style),
        frame_id="a4",
    )


def _good_photo(**over):
    from tests.curated_picture_fixtures import drawn_picture

    picture = drawn_picture(size=(2400, 1600), url="https://img.example/lead.jpg", **over)
    facts = picture.facts.model_copy(
        update={"capacity": picture.facts.capacity.model_copy(update={"focus": (0.6, 0.4)})}
    )
    return picture.model_copy(update={"facts": facts})


def _ground_reason(paper):
    page = _room_pages(paper)[0]
    return page, next(one for one in page.reasons if one.code == "room.ground")


def test_a_photograph_takes_the_sheet_when_it_passes_and_the_text_keeps_its_contrast() -> None:
    page, ground = _ground_reason(_photo_paper(_good_photo()))
    assert ground.params["ground"] == "photo", ground.params
    # The worst text on the sheet: the monument numeral is large type, which keeps `floor_large`.
    assert ground.params["contrast"] >= 3.0
    assert {one.group_id for one in page.primitives} >= {"room:photo", "room:scrim"}
    assert not any(one.group_id == "room:ground" for one in page.primitives), "word and photo both"


def test_a_picture_that_fails_a_gate_leaves_the_word_and_says_which_gate() -> None:
    small = _good_photo()
    small = small.model_copy(
        update={
            "facts": small.facts.model_copy(
                update={"capacity": small.facts.capacity.model_copy(update={"px_w": 600})}
            )
        }
    )
    _, ground = _ground_reason(_photo_paper(small))
    assert (ground.params["ground"], ground.params["why"]) == ("word", "too_small")
    _, none = _ground_reason(_photo_paper(None))
    assert none.params["why"] == "no_picture"


def test_the_photo_parameter_is_data_and_the_scrim_rises_until_the_text_passes() -> None:
    """Change only the floor: the same photograph is refused with `contrast`, or the scrim rises."""
    style = load_style()
    world = next(one for one in style.desks if one.id == "world")

    def with_floor(floor):
        comps = tuple(
            one.model_copy(
                update={
                    "room": _room_of(one).model_copy(
                        update={"photo": _photo_of(one).model_copy(update={"floor": floor})}
                    )
                }
            )
            if one.name == "page.room"
            else one
            for one in world.compositions
        )
        return style.model_copy(
            update={
                "desks": tuple(
                    world.model_copy(update={"compositions": comps}) if d is world else d
                    for d in style.desks
                )
            }
        )

    easy = _ground_reason(_photo_paper(_good_photo(), style=with_floor(3.0)))[1].params
    hard = _ground_reason(_photo_paper(_good_photo(), style=with_floor(12.0)))[1].params
    assert easy["ground"] == "photo" and hard["ground"] == "word" and hard["why"] == "contrast"


def _veil(page):
    return [one.opacity for one in page.primitives if one.group_id == "room:scrim"]


def test_the_veil_is_thin_where_no_text_stands_and_thick_where_it_does() -> None:
    """The picture shows between the lines: the veil is not one sheet."""
    page, ground = _ground_reason(_photo_paper(_good_photo()))
    veil = _veil(page)
    assert ground.params["ground"] == "photo"
    assert len(set(veil)) > 3, "one flat sheet, not a veil that follows the text"
    assert min(veil) < max(veil) - 0.15
    assert min(veil) >= ground.params["scrim_open"] - 1e-9


def test_a_measured_flat_picture_is_refused_and_says_flat() -> None:
    flat = _good_photo()
    flat = flat.model_copy(
        update={
            "facts": flat.facts.model_copy(
                update={"capacity": flat.facts.capacity.model_copy(update={"contrast": 0.02})}
            )
        }
    )
    _, ground = _ground_reason(_photo_paper(flat))
    assert (ground.params["ground"], ground.params["why"]) == ("word", "flat")


def test_a_short_ledger_fills_its_slack_with_the_rooms_own_axis_and_says_so() -> None:
    """GAP-65: the ledger's foot is the axis block (a second consumer), stated as `room.slack`."""
    papers = _room_pages(
        _photo_paper(_good_photo(), breadths=(8, 5, 4, 3, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1))
    )
    ledger = next(p for p in papers if any(r.code == "room.ledger" for r in p.reasons))
    slack = next((r for r in ledger.reasons if r.code == "room.slack"), None)
    assert slack is not None and slack.params["filled_by"] == "axis", ledger.reasons
    assert any(one.group_id == "room:axis" for one in ledger.primitives)


def test_axis_day_labels_never_overlap_each_other_or_leave_the_sheet() -> None:
    for page in _room_pages(
        _photo_paper(_good_photo(), breadths=(8, 5, 4, 3, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1))
    ):
        labels = sorted(
            (one for one in page.primitives if one.role == "label" and one.y_px > 900),
            key=lambda one: one.x_px,
        )
        for a, b in itertools.pairwise(labels):
            if abs(a.y_px - b.y_px) < 4:
                assert a.x_px + a.w_px <= b.x_px, (a.lines[0].text, b.lines[0].text)
        assert all(one.x_px >= 0 for one in labels)


def test_a_ground_word_in_the_head_band_stays_on_the_sheet() -> None:
    """M5: text across the middle and foot left the head band the least covered, and the word
    printed at y < 0, which the plan refuses: a quiet night did not compose."""
    from app.curated.flow.form_primitives import _text
    from app.curated.flow.screen_furniture import cut_of
    from app.curated.flow.topic_room import _ground

    style = load_style()
    spec = _room_of(next(d for d in style.desks if d.id == "world").compositions[0])
    busy = [
        _text(
            "body",
            "x",
            x=0,
            y=y,
            w=700,
            h=120,
            size=20,
            cut=cut_of(style, spec.label_type, fallback="label"),
            tone="chalk",
        )
        for y in (330, 460, 590, 720, 850, 980)
    ]
    word, params = _ground(style, spec, "World", busy, x0=0, w=700, h=1000)
    assert params["band"] == "head"
    assert word is not None and word.y_px >= 0


def test_one_story_and_one_report_read_in_the_singular() -> None:
    page = _room_pages(_paper(load_style(), [1]))[0]
    texts = " ".join(_texts(page)).lower()
    assert "1 story · 1 report" in texts, texts
    assert "1 stories" not in texts and "1 reports" not in texts


def test_four_nights_print_four_forms_and_no_block_leaves_the_sheet() -> None:
    """M5, law 1: the material changes the page. Busy, mid, quiet and one story state different
    tiers, and every box stays inside the frame."""
    style = load_style()
    nights = {
        "busy": [14, 11, 9, 7, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1],
        "mid": [6, 5, 4, 4, 3],
        "quiet": [2, 1, 1],
        "one": [1],
    }
    tiers = {}
    for name, breadths in nights.items():
        page = _room_pages(_paper(style, breadths))[0]
        tiers[name] = next(r.params["tier"] for r in page.reasons if r.code == "room.tier")
        assert all(
            one.x_px >= 0 and one.y_px >= 0 and one.x_px + one.w_px <= 794 + 1
            for one in page.primitives
        ), name
    assert tiers["busy"] != tiers["mid"] != tiers["quiet"], tiers
    assert len({tiers["busy"], tiers["mid"], tiers["quiet"]}) == 3, tiers


def test_a_ground_word_steps_down_to_a_clear_band_or_is_dropped_and_says_so() -> None:
    """GAP-67: when every band is covered the word shrinks; when no size is clear it is dropped."""
    from app.curated.flow.form_primitives import _text
    from app.curated.flow.screen_furniture import cut_of
    from app.curated.flow.topic_room import _ground

    style = load_style()
    spec = _room_of(next(d for d in style.desks if d.id == "world").compositions[0])
    cut = cut_of(style, spec.label_type, fallback="label")

    def rows(*ys):
        return [
            _text("label", "x", x=0, y=y, w=700, h=60, size=20, cut=cut, tone="chalk") for y in ys
        ]

    # Text to 900 of 1000 leaves 100 px: the full-width word (130 px) collides, a smaller fits.
    word, params = _ground(style, spec, "World", rows(*range(0, 900, 60)), x0=0, w=700, h=1000)
    assert word is not None and float(params["scale"]) < 1.0, params
    assert float(params["covered"]) <= spec.ground_max_cover
    # Text everywhere: no size is clear, so no word, with the reason.
    word, params = _ground(style, spec, "World", rows(*range(0, 1000, 60)), x0=0, w=700, h=1000)
    assert word is None and (params["ground"], params["why"]) == ("none", "covered"), params
    # The parameter is data: a permissive row keeps the full word over the same text.
    loose = spec.model_copy(update={"ground_max_cover": 1.0})
    word, params = _ground(style, loose, "World", rows(*range(0, 1000, 60)), x0=0, w=700, h=1000)
    assert word is not None and params["scale"] == 1.0


def _numeral(page):
    """The one text set at monument scale: the lead's breadth, counted."""
    return [
        p
        for p in page.primitives
        if p.type == "text" and (p.size_px or 0) >= 150 and (p.opacity or 1) == 1
    ]


def _gauge(page):
    return next(p for p in page.primitives if (p.group_id or "").endswith("room:gauge"))


def test_a_broad_lead_prints_its_breadth_as_a_monument_the_ticks_stand_beside() -> None:
    """DK0554 M8: the count is the poster. One numeral at display scale, one tall tick per outlet.

    The ticks stand as tall as the numeral's ink, so the reader can count the newsrooms with
    their own eyes and the number beside them proves itself.
    """
    page = _room_pages(_paper(load_style(), [8, 5, 3, 2, 1]))[0]
    (numeral,) = _numeral(page)
    assert [line.text for line in numeral.lines] == ["8"]
    gauge = _gauge(page)
    assert len(gauge.shape) == 8
    assert gauge.h_px >= 0.6 * numeral.size_px, "the ticks stand as tall as the numeral"
    assert gauge.x_px > numeral.x_px, "the ticks stand beside the numeral, not under it"
    assert numeral.x_px + numeral.w_px <= gauge.x_px + 1, "the two never overlap"
    assert numeral.tone == "accent"


def test_a_quiet_night_has_no_monument_and_the_parameter_is_data() -> None:
    """A lead two newsrooms filed sets its headline huge instead; a tier without the row is old."""
    style = load_style()
    assert not _numeral(_room_pages(_paper(style, [2, 1, 1, 1]))[0])
    world = next(one for one in style.desks if one.id == "world")
    room = _room_of(world.compositions[0])
    tiers = tuple(one.model_copy(update={"numeral_type": None}) for one in room.tiers)
    flat = world.model_copy(
        update={
            "compositions": (
                world.compositions[0].model_copy(
                    update={"room": room.model_copy(update={"tiers": tiers})}
                ),
                *world.compositions[1:],
            )
        }
    )
    other = style.model_copy(
        update={"desks": tuple(flat if one.id == "world" else one for one in style.desks)}
    )
    page = _room_pages(_paper(other, [8, 5, 3, 2, 1]))[0]
    assert not _numeral(page)
    assert _gauge(page).h_px <= room.gauge_px


def _with_room(style, **over):
    """The world desk's room row with `over` stated, for a parameter or a second consumer."""
    world = next(one for one in style.desks if one.id == "world")
    first = world.compositions[0]
    room = _room_of(first).model_copy(update=over)
    changed = world.model_copy(
        update={"compositions": (first.model_copy(update={"room": room}), *world.compositions[1:])}
    )
    return style.model_copy(
        update={"desks": tuple(changed if one.id == "world" else one for one in style.desks)}
    )


def test_ticks_thinner_than_the_pitch_floor_drop_the_monument_and_say_so() -> None:
    page = _room_pages(
        _paper(
            _with_room(
                load_style(),
                monument_gap_px=120,
                monument_min_pitch_px=50,
                monument_arrangements=("beside",),
            ),
            [8, 5, 3, 2],
        )
    )[0]
    assert not _numeral(page)
    assert any(
        r.code == "room.block_dropped" and r.params["block"] == "monument" for r in page.reasons
    )


def test_a_second_desk_inherits_the_monument_by_data_alone() -> None:
    style = load_style()
    world = next(one for one in style.desks if one.id == "world")
    tech = world.model_copy(
        update={
            "id": "tech",
            "name": "Tech",
            "position": 20,
            "claim": [world.claim[0].model_copy(update={"value": "tech"})],
        }
    )
    other = style.model_copy(update={"desks": (*style.desks, tech)})
    page = _room_pages(_paper(other, [6, 4, 2], topic="tech", desk="tech"), "tech")[0]
    assert [line.text for line in _numeral(page)[0].lines] == ["6"]


def test_a_few_newsrooms_stay_ticks_and_do_not_stretch_into_slabs() -> None:
    """The mid night: six newsrooms print ticks at the parameter's widest pitch, beside the
    numeral."""
    style = load_style()
    page = _room_pages(_paper(style, [6, 4, 2]))[0]
    gauge = _gauge(page)
    widest = 24
    assert gauge.w_px <= 6 * widest, "six ticks, not six slabs"
    narrow = _room_pages(_paper(_with_room(style, monument_max_pitch_px=60), [6, 4, 2]))[0]
    assert _gauge(narrow).w_px > gauge.w_px, "the parameter is data: a wider pitch widens the gauge"


def test_a_monument_that_does_not_fit_beside_stacks_and_says_so() -> None:
    """GAP-69: the layout changes, not the material. Beside refused, the ticks go under."""
    style = _with_room(load_style(), monument_gap_px=120, monument_min_pitch_px=50)
    page = _room_pages(_paper(style, [8, 5, 3, 2, 1]))[0]
    (numeral,) = _numeral(page)
    gauge = _gauge(page)
    assert gauge.x_px == numeral.x_px, "the ticks start at the numeral's left edge"
    assert gauge.y_px >= numeral.y_px + 0.7 * numeral.size_px, "and stand under it"
    assert len(gauge.shape) == 8
    monument = next(r for r in page.reasons if r.code == "room.monument")
    assert monument.params["arrangement"] == "stacked"


def test_the_default_monument_stands_beside_and_states_it() -> None:
    page = _room_pages(_paper(load_style(), [8, 5, 3, 2, 1]))[0]
    monument = next(r for r in page.reasons if r.code == "room.monument")
    assert monument.params["arrangement"] == "beside"


def test_a_room_page_on_the_phone_keeps_its_ink_above_the_content_foot() -> None:
    """The ground word's box ends at the capitals' foot and "+ N more" never drops below the
    content foot (seen 6 December: 22 px and 7 px past it on the phone)."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    foot = frame.height_px - frame.margin_bottom_px
    paper = _paper(style, [14, 11, 9, 7, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1], frame_id="phone")
    for page in [*_room_pages(paper), _ledger_page(paper)]:
        for one in page.primitives:
            if one.role in ("folio", "credit") or one.type == "picture":
                continue
            assert one.y_px + one.h_px <= foot, (page.n, one.role, one.group_id)


def test_the_phone_room_sets_its_headline_from_the_phone_cell_and_keeps_words_whole() -> None:
    """A phone room headline is the phone's type row, never A4's 84 px poster (blind F-003)."""
    style = load_style()
    title = "SpaceX (SPCX.US) Intensifies Lunar Communications"
    pool = [_story(n, b) for n, b in enumerate([2, 1, 1, 1])]
    pool[0] = pool[0].model_copy(update={"title": title})
    lead = facts("lead", minutes=8, words=1600, source="src1", title=title)
    plan = edit(
        edition(lead, *pool, source_desks={"src1": "news", "wire": "world"}),
        style=style,
    )
    paper = book.compose(
        style=style,
        plan=plan,
        facts={one.item_id: one for one in (lead, *pool)},
        cuts=cuts_for(style),
        frame_id="phone",
    )
    page = _room_pages(paper)[0]
    headline = next(one for one in page.primitives if one.slot == "lead")
    phone = next(one for one in style.frames if one.frame_id == "phone")
    expected = phone.type_scale.spec(
        "room-headline-quiet", style.types["room-headline-quiet"]
    ).size_px
    assert headline.size_px == expected
    chosen = next(one for one in (lead, *pool) if one.item_id == headline.item_id)
    assert " ".join(line.text for line in headline.lines).split() == chosen.title.split()
    foot = phone.height_px - phone.margin_bottom_px
    assert headline.y_px + headline.h_px <= foot
    assert not [one for one in page.primitives if one.role == "label" and one.y_px >= foot]


def test_contents_refs_name_the_first_page_each_desk_owns() -> None:
    """A form/exhibit desk's contents number is its own page, not a later row page (F-007/8)."""
    style = load_style()
    paper = _paper(style, [8, 5, 3, 2, 1])
    contents = next(one for one in paper.pages if one.role == "contents")
    body = [one for one in paper.pages if one.role == "body"]
    owned = {}
    for page in body:
        if page.desk and page.desk not in owned:
            owned[page.desk] = page.n
    assert owned, "the fixture prints at least one desk"
    for desk_id, page_n in owned.items():
        assert contents.refs.get(f"_desk:{desk_id}") == page_n, (desk_id, page_n, contents.refs)
