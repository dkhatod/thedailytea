"""Falsifiers for the widened block language: layer, effects and the cap role.

The real consumer is the page plan the reader draws. These tests work from the
style's own types and the composer's own parts, so a contract that loads but
cannot be drawn fails here before the reel does.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.curated.contracts.block_language import Block, Primitive
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import chord_for
from app.curated.contracts.facts import Entry, EntryTitles
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive as PagePrimitive
from app.curated.contracts.page_plan import TextLine
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow import compose
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.measure.block_layout import render
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction
from tests.test_curated_editor_corpus import requires_corpus

STYLE = load_style()
CUTS = cuts_for(STYLE)


@requires_corpus
def test_a_route_with_no_named_composition_prints_through_the_composer() -> None:
    """A news route has no named blocks; its own drawer must not enter composition."""
    day = one_day_edition("fullstory-2026-11-16", desks=True)
    assert day.plan.art.route is not None
    assert day.plan.art.route.route_id == "news.front"
    page = compose(
        style=STYLE,
        plan=day.plan,
        facts={item.item_id: item for item in day.pool},
        frame_id="a4",
    )
    assert page.pages


def test_the_house_night_is_a_parameter_and_moves_the_colour_field() -> None:
    """D165 law 2: a work with no usable art prints the sheet's night, and one row moves it.

    The falsifier is the reader's own field: the same slab, the same form and the same entry,
    two styles that differ only in `colour.night`, print two different grounds, and each is
    the chord the one recipe gives for its own row.
    """
    direction = _direction()
    frame = STYLE.frames[0]
    slab = Primitive(type="rule", effects=("field.from_palette",), group="sky:")
    artless = _entry().model_copy(update={"colour": None})

    def ground(style: Style) -> PagePrimitive:
        return compile_effects(
            slab,
            _part("ground"),
            style=style,
            direction=direction,
            frame=frame,
            entry=artless,
        )

    document = style_document()
    document["tokens"]["colours"]["house-night"] = "#3a1a4a"
    moved = Style.model_validate(document)
    stock = ground(STYLE).form
    other = ground(moved).form
    assert stock is not None and other is not None
    assert stock.night == chord_for("#101a36").night
    assert other.night == chord_for("#3a1a4a").night
    assert stock.night != other.night
    # The field also names the show whose art it grounds, so the judge traces the chord.
    assert ground(STYLE).picture_item_id == artless.entry_id


def _layer(children: list[Primitive], **slots: object) -> Primitive:
    return Primitive(
        type="layer",
        source="entry.banner",
        children=children,
        **slots,  # type: ignore[arg-type]
    )


def _entry() -> Entry:
    return Entry(
        entry_id="anilist:195516:09",
        series="The Apothecary Diaries Season 3",
        series_id="anilist:195516",
        episode=9,
        of=None,
        airs_at=datetime(2026, 11, 27, 9, 0, tzinfo=UTC),
        colour="#e4a128",
        studio="TOHO",
        titles=EntryTitles(),
    )


def _direction() -> FormDirection:
    item = facts("i1", kind="video", title="Watching · Anime", minutes=10, picture=False)
    item = item.model_copy(
        update={"shape": "programme", "entries": (_entry(),), "lead_colour": "#e4a128"}
    )
    # The entry aired on 27 Nov; on the fixture's default 15 Nov day it is a
    # future band, and `printed_items` correctly withholds it. State the day
    # the release facts belong to so the watching route can seat its band.
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}, day=date(2026, 11, 28)),
        cut_rule=HOUSE_RULE,
        style=STYLE,
    )
    art = styled_direction(plan, {"i1": item}, STYLE)
    assert art.forms
    return art.forms[0]


def _part(role: str = "label") -> Part:
    return Part(
        type="text",
        role=role,  # type: ignore[arg-type]
        tone="paper",
        cut="newsreader-400-opsz16",
        size_px=11,
        line_px=13,
        w_px=286,
        height_px=15,
        lines=(TextLine(text="Ep 09 · Fri 27 Nov", width_px=120),),
    )


def test_a_layer_holds_one_mass_and_a_closed_anchor() -> None:
    """Two pictures, a nested layer or a numeric alignment is refused at load."""
    picture = Primitive(type="picture", source="entry.banner")
    good = _layer([picture, Primitive(type="text", style="label", text="Ep")])
    assert good.effects == ()
    with pytest.raises(ValidationError):
        _layer([picture, picture.model_copy()])
    with pytest.raises(ValidationError):
        _layer([_layer([picture])])
    with pytest.raises(ValidationError):
        _layer([picture], align_anchor=12)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Primitive(type="text", text="Ep", anchor="picture.quiet")


def test_the_four_effects_compile_onto_existing_plan_fields() -> None:
    """No effect adds a primitive: it writes tone, src, role or a form mark."""
    direction = _direction()
    frame = STYLE.frames[0]
    slab = Primitive(type="rule", effects=("field.from_palette", "scrim", "bleed"), group="sky:")
    plan = compile_effects(
        slab, _part("ground"), style=STYLE, direction=direction, frame=frame, entry=_entry()
    )
    assert plan.form is not None
    assert plan.form.effects == ("field.from_palette", "scrim", "bleed")
    assert plan.form.night is not None and plan.form.scrim_px == 260
    assert plan.x_px == 0 and plan.w_px == frame.width_px
    # A full-bleed field carries the one bleed MARK the reader uses to drop the
    # picture's default hairline (design §13, 30 Nov: the dark plane bleeds to the
    # edges the style names). It is still one mark: the effects list names it once.
    assert plan.form.bleed
    assert plan.form.effects.count("bleed") == 1

    numeral = Primitive(type="text", effects=("numeral.clip",))
    cut = compile_effects(
        numeral, _part("body"), style=STYLE, direction=direction, frame=frame, entry=_entry()
    )
    assert cut.role == "numeral"
    # `cross`/`monumental` are the form's one decision, stamped on the page's first numeral
    # by `compile_form_marks`; the effect cuts the glyphs and states the fill's fallback.
    assert cut.form is not None and not cut.form.cross and not cut.form.monumental
    assert cut.form.fill_fallback is not None and cut.form.fill_fallback.edge_px > 0
    assert cut.form.effects == ("numeral.clip",)


def test_the_drop_cap_role_reserves_its_measured_width() -> None:
    """A type role states the initial; the composer breaks around it once."""
    cap = STYLE.types["body"].model_copy(update={"initial_lines": 2})
    style = Style.model_validate(
        {**STYLE.model_dump(by_alias=True), "types": {**STYLE.types, "body-dropcap": cap}}
    )
    text = " ".join(["The evening began quietly and then everything changed"] * 5)
    block = Block(needs=[], primitives=[Primitive(type="text", style="body-dropcap", text=text)])
    style = style.model_copy(update={"blocks": {**style.blocks, "cap-test": block}})
    parts = render(style, "cap-test", BlockContext(values={}), 306, CUTS)
    assert parts and parts[0].initial_lines == 2
    assert all(line.width_px <= 306 for line in parts[0].lines)
    plan = compile_effects(
        block.primitives[0], parts[0], style=style, direction=_direction(), frame=STYLE.frames[0]
    )
    assert plan.initial_lines == 2


def _plans():
    """One real programme day through the composed paper."""
    from app.services.curated_compose import compose_plans

    item = facts("i1", kind="video", title="Watching · Anime", minutes=10, picture=False)
    item = item.model_copy(
        update={"shape": "programme", "entries": (_entry(),), "lead_colour": "#e4a128"}
    )
    plan = make_plan(
        edition(item, source_desks={"src1": "watching"}), cut_rule=HOUSE_RULE, style=STYLE
    )
    return compose_plans(style=STYLE, editorial=plan, facts={"i1": item}, frames=("a4",))


def test_the_reading_order_is_the_draw_order() -> None:
    """A positioned layer is still HTML text in the order the reader reads it."""
    plan = _plans().page_plans["a4"]
    expected = [(page.n, index) for page in plan.pages for index in range(len(page.primitives))]
    assert [(one.page_n, one.index) for one in plan.reading_order] == expected
    assert {one.role for page in plan.pages for one in page.primitives} >= {
        "masthead",
        "title",
        "label",
    }
