"""Effects are recipes: the style ships them, a block names them, and the load enforces it.

ADR-0122 item 7 turns the closed `EffectCode` set into the set of shipped recipes. Three
properties make that real, and each has a falsifier here:

* the four effects the paper shipped are **rows** in `effects.json`, one stamp each, so the
  plans they compose are the plans they composed before (the five-night byte oracle proves the
  pages; this file proves the mechanism on the composer's own call);
* deleting a recipe **refuses the style at load** and names the block that lost its look — the
  parameter test: data changes the paper, and no Python changed;
* a new recipe is a row: a block that names it draws the steps it states, with no engine edit.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.curated.contracts.block_language import Block, Primitive
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.effect_recipe import EffectRecipe, EffectRecipeSheet, SetStep, StampStep
from app.curated.contracts.facts import Entry, EntryTitles
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import TextLine
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.placement_errors import FlowError
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction

STYLE = load_style()
CUTS = cuts_for(STYLE)

#: The four effects the paper shipped before ADR-0122, and the one stamp each is.
SHIPPED = {
    "field.from_palette": "chord",
    "scrim": "scrim",
    "numeral.clip": "numeral_fill",
    "bleed": "bleed",
}


def test_the_shipped_style_ships_the_four_effects_as_recipes() -> None:
    """Every effect a block names is a recipe row, one stamp each, named after the old code."""
    recipes = STYLE.effect_recipes
    assert set(SHIPPED) <= set(recipes)
    for effect, stamp in SHIPPED.items():
        steps = recipes[effect].steps
        assert len(steps) == 1
        assert isinstance(steps[0], StampStep) and steps[0].stamp == stamp
    named = {effect for block in STYLE.blocks.values() for effect in _effects(block)}
    assert named <= set(recipes), "the style's own blocks name their recipes"


def _effects(block: Block) -> list[str]:
    found: list[str] = []

    def walk(primitive: Primitive) -> None:
        found.extend(primitive.effects)
        for child in primitive.children:
            walk(child)

    for one in block.primitives:
        walk(one)
    return found


def _style_with(recipes: dict[str, EffectRecipe], blocks: dict[str, Block] | None = None) -> Style:
    """A real style document with a changed recipe table: the parameter, as data."""
    document = style_document("magazine")
    document["effect_recipes"] = {
        key: recipe.model_dump(exclude_defaults=True) for key, recipe in recipes.items()
    }
    if blocks is not None:
        document["blocks"] = {
            **{key: one.model_dump() for key, one in STYLE.blocks.items()},
            **{key: one.model_dump() for key, one in blocks.items()},
        }
    return Style.model_validate(document)


def test_deleting_a_recipe_refuses_the_style_and_names_the_block() -> None:
    """The parameter: remove the row and the load says which block lost its look."""
    kept = {key: one for key, one in STYLE.effect_recipes.items() if key != "numeral.clip"}
    with pytest.raises(ValidationError) as refused:
        _style_with(kept)
    message = str(refused.value)
    assert "effect.recipe_unknown" in message
    assert "numeral.clip" in message
    # It names a block that really uses it, so a designer knows where to look.
    assert any(
        name in message for name in STYLE.blocks if "numeral.clip" in _effects(STYLE.blocks[name])
    )


def test_a_new_recipe_is_a_row_and_draws_its_steps() -> None:
    """A block names a recipe no code knows; the composer runs the steps the style states."""
    glow = EffectRecipe(
        recipe_id="glow",
        steps=(
            StampStep(stamp="chord"),
            SetStep(set_field="role", value="numeral"),
            SetStep(set_field="z", value=3),
        ),
    )
    recipes = {**STYLE.effect_recipes, "glow": glow}
    block = Block(
        needs=[],
        primitives=[
            Primitive(
                type="text",
                style="label",
                text="Ep 09",
                effects=("glow",),
                z=1,
            )
        ],
    )
    style = _style_with(recipes, {"glow-row": block})
    parts = render(style, "glow-row", BlockContext(values={}), 286, CUTS)
    assert parts, "the block measures one part"
    direction = _direction(style)
    plan = compile_effects(
        block.primitives[0],
        parts[0],
        style=style,
        direction=direction,
        frame=style.frames[0],
        entry=_entry(),
    )
    # The chord stamp ran: the entry's own measured palette is on the mark.
    assert plan.form is not None and plan.form.night is not None
    assert plan.form.effects == ("glow",)
    # The constant writes ran: the recipe's own role and z are on the plan.
    assert plan.role == "numeral" and plan.z == 3


def test_an_effect_the_style_does_not_ship_is_refused_at_compose() -> None:
    """A row built by hand naming an unshipped effect gets the same answer as the load."""
    block = Block(
        needs=[],
        primitives=[Primitive(type="text", style="label", text="Ep", effects=("ghost",))],
    )
    # The load refuses an unknown effect, so a row like this can only be built by hand or by a
    # caller editing a frozen model: bypass the validator to reach the composer's own guard.
    style = STYLE.model_copy(
        update={"blocks": {**STYLE.blocks, "ghost-row": block}, "effect_recipes": {}}
    )
    parts = render(style, "ghost-row", BlockContext(values={}), 286, CUTS)
    with pytest.raises(FlowError) as refused:
        compile_effects(
            block.primitives[0],
            parts[0],
            style=style,
            direction=_direction(style),
            frame=style.frames[0],
        )
    assert "ghost" in str(refused.value)


def test_a_recipe_states_each_step_once() -> None:
    """A look cannot be read two ways: one stamp of a kind, one write per field."""
    with pytest.raises(ValidationError):
        EffectRecipe(recipe_id="twice", steps=(StampStep(stamp="chord"), StampStep(stamp="chord")))
    with pytest.raises(ValidationError):
        EffectRecipe(
            recipe_id="twice",
            steps=(
                SetStep(set_field="role", value="numeral"),
                SetStep(set_field="role", value="x"),
            ),
        )
    sheet = EffectRecipeSheet(
        effect_recipes={"a": EffectRecipe(recipe_id="a", steps=(StampStep(stamp="scrim"),))}
    )
    with pytest.raises(ValidationError):
        EffectRecipeSheet(effect_recipes={**sheet.effect_recipes, "b": sheet.effect_recipes["a"]})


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


def _direction(style: Style) -> FormDirection:
    item = facts("i1", kind="video", title="Watching · Anime", minutes=10, picture=False)
    item = item.model_copy(
        update={"shape": "programme", "entries": (_entry(),), "lead_colour": "#e4a128"}
    )
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}, day=date(2026, 11, 28)),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    art = styled_direction(plan, {"i1": item}, style)
    assert art.forms
    return art.forms[0]


def _part() -> Part:
    return Part(
        type="text",
        role="label",
        tone="paper",
        cut="newsreader-400-opsz16",
        size_px=11,
        line_px=13,
        w_px=286,
        height_px=15,
        lines=(TextLine(text="Ep 09 · Fri 27 Nov", width_px=120),),
    )
