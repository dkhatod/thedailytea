"""The parameter: change one recipe row in the style's data and the page's drawing changes, no code.

`land.sh` refuses a lane without a parameter test, and it is right to: "effects are recipes" is a
claim about *data*, so the only honest proof is to move the data and watch the composed plan
move. This file moves `effects.json` and nothing else — no engine file, no contract, no
monkeypatch of a procedure — and composes the same block twice.

The real consumer is the page plan the reader draws, composed through the composer's own
`render` and `compile_effects`, the same two calls every page takes.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.curated.contracts.block_language import Block
from app.curated.contracts.block_language import Primitive as Row
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.effect_recipe import EffectRecipe, SetStep, StampStep
from app.curated.contracts.facts import Entry, EntryTitles, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts, styled_direction

STYLE = load_style()
CUTS = cuts_for(STYLE)

#: A block that draws a ground with the shipped `scrim` recipe: the page's own ground ink.
SCRIMMED = Block(
    needs=[],
    primitives=[
        Row(
            type="picture",
            source="picture",
            effects=("scrim",),
            group="sky:",
            min_px=300,
            max_px=300,
        )
    ],
)


def _style_with(recipes: dict[str, EffectRecipe]) -> Style:
    """The shipped style document with one recipe table swapped: the parameter, as data."""
    document = style_document("magazine")
    document["effect_recipes"] = {
        key: one.model_dump(exclude_defaults=True) for key, one in recipes.items()
    }
    document["blocks"] = {
        **document["blocks"],
        "parameter-probe": {
            "needs": [],
            "primitives": [one.model_dump() for one in SCRIMMED.primitives],
        },
    }
    return Style.model_validate(document)


def _compose(style: Style) -> Primitive:
    """One page's part, measured and compiled exactly as the composer does it."""
    parts = render(style, "parameter-probe", BlockContext(values={}, item=_item()), 300, CUTS)
    assert parts, "the probe block measures one part"
    return compile_effects(
        SCRIMMED.primitives[0],
        parts[0],
        style=style,
        direction=_direction(style),
        frame=style.frames[0],
        entry=_entry(),
    )


def test_parameter_a_recipe_row_changes_the_page() -> None:
    """One row in `effects.json` moves: the same block draws a different plan, zero code."""
    shipped = _compose(_style_with(dict(STYLE.effect_recipes)))
    assert shipped.form is not None
    assert shipped.form.scrim_px, "the shipped `scrim` recipe states the ground's band"

    # Only the recipe changes: `scrim` now runs the chord stamp instead of the scrim stamp.
    moved = {key: one for key, one in STYLE.effect_recipes.items() if key != "scrim"}
    moved["scrim"] = EffectRecipe(recipe_id="scrim", steps=(StampStep(stamp="chord"),))
    changed = _compose(_style_with(moved))

    assert changed.form is not None
    assert not changed.form.scrim_px, "the row moved, so the ground's band is gone"
    assert changed.form.night, "the chord stamp ran instead: the page states the show's night"
    assert changed.model_dump() != shipped.model_dump(), "the page's drawing changed with data"

    # And a row that sets a field, rather than a measured stamp, moves the plan too.
    setting = {key: one for key, one in STYLE.effect_recipes.items() if key != "scrim"}
    setting["scrim"] = EffectRecipe(
        recipe_id="scrim", steps=(SetStep(set_field="role", value="ground"),)
    )
    restated = _compose(_style_with(setting))
    assert restated.role == "ground"
    assert restated.form is not None and not restated.form.scrim_px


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


def _item() -> ItemFacts:
    item = facts("i1", kind="video", title="Watching · Anime", minutes=10, picture=True)
    return item.model_copy(
        update={"shape": "programme", "entries": (_entry(),), "lead_colour": "#e4a128"}
    )


def _direction(style: Style) -> FormDirection:
    item = _item()
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}, day=date(2026, 11, 28)),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    art = styled_direction(plan, {"i1": item}, style)
    assert art.forms
    return art.forms[0]
