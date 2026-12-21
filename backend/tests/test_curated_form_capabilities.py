"""FormRoute lane 3: five capabilities, one art authority, existing plan marks.

The red revision has no builder, no mark compiler and no style token for rhythm or
immersion. Each test imports the missing contract inside its body, so red names the
absent behaviour instead of failing at collection.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import FORM_REASON_CODES
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.editor.edition_plan import make_plan
from app.curated.editor.route import require_form_reasons
from app.curated.facts.pictures import sized
from app.curated.flow.form_material import house_night
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction

CAPABILITIES = (
    "art.form_plane",
    "art.form_fill",
    "art.form_scale",
    "art.form_palette",
    "art.form_kicker",
)


def _entry(index: int, *, art: bool = True) -> Entry:
    """One aired episode: it aired before the edition's own morning (amendment 25).

    An episode that airs after the edition's morning is a coming-up row, not a release
    band, so `printed_items` keeps only the ones the paper could print; a December airing
    on a 15 November day left the route's franchise count at 0 and no form could fire.
    """
    return Entry(
        entry_id=f"anilist:{195516 + index}:{10 + index}",
        series="The Apothecary Diaries Season 3",
        series_id=f"anilist:{195516 + index}",
        episode=10 + index,
        of=12,
        airs_at=datetime(2026, 11, 1 + index % 13, 14, 0, tzinfo=UTC),
        picture=(
            sized(
                url=f"https://example.test/{index}.jpg",
                width=1600,
                height=1000,
                credit="AniList",
                focus_x=0.5,
                focus_y=0.4,
            )
            if art
            else None
        ),
        colour="#e4a128" if art else None,
    )


def _watching(
    *, entries: int = 1, title: str = "The Apothecary Diaries", art: bool = True
) -> tuple[Any, dict[str, ItemFacts]]:
    """A plan with a watching desk and typed programme facts, as the editor builds them."""
    item = facts("i1", kind="video", title=title, minutes=10, picture=False)
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": tuple(_entry(index, art=art) for index in range(entries)),
            "lead_colour": "#e4a128" if art else None,
        }
    )
    # A desk plan states the paper's style: the editor refuses one without the section
    # records rather than resolving claims against a guess (ADR-0100, 1 Dec 2026).
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}),
        cut_rule=HOUSE_RULE,
        style=load_style(),
    )
    return plan, {"i1": item}


def _direction(plan: Any, by_id: dict[str, ItemFacts], style: Any = None) -> Any:
    """One editor record with the style-order seed the plan maker would supply."""
    try:
        return styled_direction(plan, by_id, style)
    except TypeError as error:
        pytest.fail(f"build_direction does not emit form records from style: {error}")


def _text(role: str, group_id: str | None = None) -> Primitive:
    """One text primitive; the mark decides whether it becomes a numeral."""
    return Primitive(
        type="text",
        role=role,  # type: ignore[arg-type]
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=20,
        cut="body",
        lines=[TextLine(text="The Apothecary Diaries", width_px=80)],
        group_id=group_id,
    )


def _primitives() -> list[Primitive]:
    """Five existing primitive types the marks may land on; no new primitive is needed."""
    return [
        Primitive(role="picture", type="picture", x_px=0, y_px=0, w_px=100, h_px=80),
        _text("label"),  # the numeral's target before the compiler marks it
        _text("title"),
        Primitive(role="rule", type="rule", x_px=0, y_px=120, w_px=100, h_px=1),
        _text("label", "kicker"),
    ]


def _compile(direction: Any, by_id: dict[str, ItemFacts], style: Any = None) -> list[Primitive]:
    try:
        from app.curated.flow.compile_form_marks import compile_form_marks
    except (ImportError, AttributeError) as error:
        pytest.fail(f"the form-mark compiler is absent: {error}")
    form = direction.forms[0] if hasattr(direction, "forms") else direction
    return compile_form_marks(form, _primitives(), by_id, night=house_night(style or load_style()))


def _marks(primitives: list[Primitive]) -> list[Any]:
    return [primitive.form for primitive in primitives if primitive.form is not None]


def test_build_direction_emits_five_capability_records_once() -> None:
    """One selected route gives one record with one reason per capability decision."""
    plan, by_id = _watching()
    direction = _direction(plan, by_id)
    assert len(direction.forms) == 1
    form = direction.forms[0]
    assert [reason.code for reason in form.reasons] == list(CAPABILITIES)
    assert all(reason.kind == "art" for reason in form.reasons)
    assert all(
        isinstance(value, (str, int, float, bool))
        for reason in form.reasons
        for value in reason.params.values()
    )
    assert form.plane.cross is not None
    assert form.plane.cross.element == "episode.numeral"
    assert form.scale.monumental == "episode.numeral"
    assert tuple(form.scale.roles) == ("display", "small")
    require_form_reasons(direction)


def test_capabilities_compile_to_existing_plan_marks() -> None:
    """Each decision lands on a primitive the reader already draws; no new type appears."""
    plan, by_id = _watching()
    primitives = _compile(_direction(plan, by_id), by_id)
    assert {primitive.type for primitive in primitives} <= {
        "text",
        "line",
        "picture",
        "rule",
        "marks",
        "rows",
    }
    marks = _marks(primitives)
    assert {mark.plane for mark in marks if mark.plane is not None} == {
        "atmosphere",
        "art",
        "type",
    }
    assert sum(1 for mark in marks if mark.cross) == 1
    assert sum(1 for mark in marks if mark.monumental) == 1
    assert any(mark.fill_src == "entry.picture" for mark in marks)
    assert any(mark.fill_colour == "#e4a128" for mark in marks)
    assert any(
        mark.fill_fallback is not None and mark.fill_fallback.tone == "chalk" for mark in marks
    )
    assert any(mark.tint is not None for mark in marks)
    assert any(mark.kicker == "binge_drop" for mark in marks)
    from app.curated.flow.compile_form_marks import validate_form_marks

    assert validate_form_marks(primitives) is None


@pytest.mark.parametrize("entries", [1, 1000])
def test_extreme_entry_counts_keep_one_crossing_and_one_monumental(entries: int) -> None:
    """Neither extreme adds a second focal decision; the band structure still changes."""
    plan, by_id = _watching(entries=entries)
    form = _direction(plan, by_id).forms[0]
    marks = _marks(_compile(_direction(plan, by_id), by_id))
    assert sum(1 for mark in marks if mark.cross) == 1
    assert sum(1 for mark in marks if mark.monumental) == 1
    scale = next(reason for reason in form.reasons if reason.code == "art.form_scale")
    assert scale.params["entries"] == entries
    plane = next(reason for reason in form.reasons if reason.code == "art.form_plane")
    ceiling = load_style().tokens.form.root["plane.watch"].max_bands
    assert ceiling is not None
    assert plane.params["bands"] == min(entries, ceiling)
    assert len(form.plane.rhythm) == plane.params["bands"]


def test_extremes_draw_different_structures_not_one_squeezed_template() -> None:
    """A/B: 1 and 1,000 entries change the style-derived band sequence."""
    thin_plan, thin_facts = _watching(entries=1)
    thick_plan, thick_facts = _watching(entries=1000)
    thin = _direction(thin_plan, thin_facts).forms[0]
    thick = _direction(thick_plan, thick_facts).forms[0]
    ceiling = load_style().tokens.form.root["plane.watch"].max_bands
    assert ceiling is not None
    assert len(thin.plane.rhythm) == 1
    assert len(thick.plane.rhythm) == ceiling
    assert thin.plane.rhythm[0] == thick.plane.rhythm[0]
    assert len(set(thick.plane.rhythm)) > 1
    thin_reason = next(reason for reason in thin.reasons if reason.code == "art.form_plane")
    thick_reason = next(reason for reason in thick.reasons if reason.code == "art.form_plane")
    assert thin_reason.params["bands"] != thick_reason.params["bands"]
    assert thin_reason.params["rhythm"] != thick_reason.params["rhythm"]


def test_long_title_moves_the_monumental_role_to_small() -> None:
    """A 120-character title keeps one monumental mark but does not set display."""
    plan, by_id = _watching(title="The Apothecary Diaries " * 6)
    form = _direction(plan, by_id).forms[0]
    scale = next(reason for reason in form.reasons if reason.code == "art.form_scale")
    assert form.scale.monumental_role == "small"
    assert scale.params["why"] == "long_title"
    assert scale.params["chars"] >= 120
    marks = _marks(_compile(_direction(plan, by_id), by_id))
    assert [mark.scale_role for mark in marks if mark.scale_role is not None] == ["small"]
    assert sum(1 for mark in marks if mark.monumental) == 1


def test_the_house_night_is_the_marks_second_consumer_with_data_only() -> None:
    """The second consumer: the form compiler's marks print the same row the field does.

    A show with no usable art takes the sheet's night, and moving that one row moves every
    mark the grid prints — no code changes, so the fallback is data (D165 law 2).
    """
    from app.curated.contracts.style import Style
    from app.curated.styles import style_document

    plan, by_id = _watching(art=False)
    stock = load_style()
    document = style_document()
    document["tokens"]["colours"]["house-night"] = "#3a1a4a"
    moved = Style.model_validate(document)
    here = _marks(_compile(_direction(plan, by_id, stock), by_id, stock))[0]
    there = _marks(_compile(_direction(plan, by_id, moved), by_id, moved))[0]
    assert here.night == "#181a20"  # chord_for("#101a36"): the sheet's own night, mixed
    assert there.night != here.night
    assert there.accent != here.accent


def test_no_art_states_the_fallback_and_draws_no_frame() -> None:
    """Absence is a decision with a reason and a fallback mark, not an empty frame."""
    plan, by_id = _watching(art=False)
    direction = _direction(plan, by_id)
    codes = [reason.code for reason in direction.forms[0].reasons]
    assert "art.no_art" in codes
    assert "art.fill_fallback" in codes
    marks = _marks(_compile(direction, by_id))
    assert not any(mark.fill_src is not None for mark in marks)
    assert any(
        mark.fill_fallback is not None and mark.fill_fallback.tone == "chalk" for mark in marks
    )


def test_second_monumental_is_refused() -> None:
    """Positive control: inject a second monumental mark and the plan is refused."""
    from app.curated.contracts.form_route import FormRouteError
    from app.curated.flow.compile_form_marks import validate_form_marks

    plan, by_id = _watching()
    primitives = _compile(_direction(plan, by_id), by_id)
    marked = next(
        primitive for primitive in primitives if primitive.form and primitive.form.monumental
    )
    assert marked.form is not None
    other = next(primitive for primitive in primitives if primitive is not marked)
    primitives[primitives.index(other)] = other.model_copy(
        update={"form": marked.form.model_copy(update={"monumental": True, "cross": False})}
    )
    with pytest.raises(FormRouteError) as caught:
        validate_form_marks(primitives)
    assert caught.value.code == "art.second_monumental"
    assert caught.value.params["count"] == 2


def test_second_crossing_is_refused() -> None:
    """Positive control: the same boundary for the one crossing."""
    from app.curated.contracts.form_route import FormRouteError
    from app.curated.flow.compile_form_marks import validate_form_marks

    plan, by_id = _watching()
    primitives = _compile(_direction(plan, by_id), by_id)
    marked = next(primitive for primitive in primitives if primitive.form and primitive.form.cross)
    assert marked.form is not None
    other = next(primitive for primitive in primitives if primitive is not marked)
    primitives[primitives.index(other)] = other.model_copy(
        update={"form": marked.form.model_copy(update={"cross": True, "monumental": False})}
    )
    with pytest.raises(FormRouteError) as caught:
        validate_form_marks(primitives)
    assert caught.value.code == "art.second_crossing"
    assert caught.value.params["count"] == 2


def test_one_authority_refuses_a_token_that_selects_an_element() -> None:
    """A token may state plane values; it may not choose the monumental element."""
    from app.curated.contracts.form_route import FormRouteError

    try:
        from app.curated.editor.form_direction import reject_element_tokens
    except (ImportError, AttributeError) as error:
        pytest.fail(f"the one-authority guard is absent: {error}")
    tokens = {
        name: value.model_dump(by_alias=True) if hasattr(value, "model_dump") else dict(value)
        for name, value in style_document()["tokens"]["form"].root.items()
    }
    assert reject_element_tokens(tokens) is None, "the house token states a crossing value only"
    tokens["plane.watch"]["monumental"] = "title"
    with pytest.raises(FormRouteError) as caught:
        reject_element_tokens(tokens)
    assert caught.value.code == "art.one_authority"
    assert caught.value.params["field"] == "monumental"


def test_rhythm_and_immersion_are_plane_data_and_prove_their_sides_differ() -> None:
    """Principles 7 and 8 travel as token values into the reason and the plan mark."""
    from app.curated.contracts.form_route import FormIds
    from app.curated.contracts.style import Style

    def styled(area: float, rhythm: list[str]) -> Any:
        document = style_document()
        values = {
            name: value.model_dump(by_alias=True) if hasattr(value, "model_dump") else dict(value)
            for name, value in document["tokens"]["form"].root.items()
        }
        values["plane.watch"]["art_area_pct"] = area
        values["plane.watch"]["bleed"] = area > 0.7
        values["plane.watch"]["rhythm"] = rhythm
        document["tokens"]["form"] = FormIds.model_validate(values)
        return Style.model_validate(document)

    plan, by_id = _watching(entries=3)
    wide = styled(0.82, ["poster", "index", "poster"])
    quiet = styled(0.55, ["list", "poster", "list"])
    wide_form = _direction(plan, by_id, wide).forms[0]
    quiet_form = _direction(plan, by_id, quiet).forms[0]
    assert wide_form.plane.art_area_pct != quiet_form.plane.art_area_pct
    assert wide_form.plane.rhythm == ("poster", "index", "poster")
    assert quiet_form.plane.rhythm == ("list", "poster", "list")
    wide_reason = next(reason for reason in wide_form.reasons if reason.code == "art.form_plane")
    quiet_reason = next(reason for reason in quiet_form.reasons if reason.code == "art.form_plane")
    assert wide_reason.params != quiet_reason.params
    wide_mark = next(mark for mark in _marks(_compile(wide_form, by_id)) if mark.art_area_pct)
    quiet_mark = next(mark for mark in _marks(_compile(quiet_form, by_id)) if mark.art_area_pct)
    assert wide_mark.bleed is True
    assert quiet_mark.bleed is False
    assert wide_mark.rhythm != quiet_mark.rhythm


def test_a_made_plan_carries_the_form_once() -> None:
    """The real editor path passes the style, so the record is on the edition's plan."""
    _plan, by_id = _watching()
    try:
        made = make_plan(
            edition(by_id["i1"], source_desks={"src1": "anime"}),
            style=load_style(),
            cut_rule=HOUSE_RULE,
        )
    except TypeError as error:
        pytest.fail(f"make_plan cannot pass a style to build_direction: {error}")
    assert len(made.art.forms) == 1
    assert [reason.code for reason in made.art.forms[0].reasons] == list(CAPABILITIES)


def test_composed_plan_carries_the_marked_form() -> None:
    """The real flow consumer receives the marks; no reader component re-decides."""
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.critic.rhythm import score
    from app.curated.flow import compose
    from app.curated.flow.compile_form_marks import apply_form_marks
    from app.curated.styles import load_style

    style = load_style()
    _plan, by_id = _watching()
    made = make_plan(
        edition(by_id["i1"], source_desks={"src1": "anime"}),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    page_plan = compose(style=style, plan=made, facts=by_id, frame_id="a4", judge=score)
    marked = apply_form_marks(page_plan, made.art, by_id, style)
    marks_by_page = [
        [primitive.form for primitive in page.primitives if primitive.form] for page in marked.pages
    ]
    assert any(marks_by_page)
    assert all(sum(1 for mark in marks if mark.cross) <= 1 for marks in marks_by_page)
    assert all(sum(1 for mark in marks if mark.monumental) <= 1 for marks in marks_by_page)
    assert any(mark.kicker == "binge_drop" for marks in marks_by_page for mark in marks)


def test_emitted_form_reasons_bind_to_style_sentences() -> None:
    """Every placeholder a reason prints is bound to a typed value from the record."""
    import re

    plan, by_id = _watching()
    style = load_style()
    for reason in _direction(plan, by_id, style).forms[0].reasons:
        says = style.reason_text[reason.code].says
        names = re.findall(r"\{([a-z_]+)\}", says)
        assert all(name in reason.params for name in names), (reason.code, names)
        for name, value in reason.params.items():
            says = says.replace("{" + name + "}", str(value))
        assert "{" not in says


def test_all_capability_codes_have_style_sentences() -> None:
    """The guard's new codes are in the style vocabulary, not just in Python."""
    style = load_style()
    for code in (
        *CAPABILITIES,
        "art.no_art",
        "art.fill_fallback",
        "art.one_authority",
        "art.second_monumental",
        "art.second_crossing",
    ):
        assert code in FORM_REASON_CODES
        assert code in style.reason_text
        assert style.reason_text[code].says
