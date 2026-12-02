"""Effects are recipes: a named, ordered combination of the drawing steps the engine owns.

ADR-0122 item 7: the closed set of effect codes becomes the set of **shipped recipes**. A
recipe names steps from a small, closed vocabulary — the measured stamps the engine already
knows (`chord`, `scrim`, `numeral_fill`, `bleed`) and constant field writes — so a new look is
a row in `styles/<name>/effects.json`, not a branch in the composer.

Two rules this module enforces, and they are the whole mechanism:

- a recipe states each stamp at most once and each set-field once, so a look cannot be read two
  ways;
- the style refuses to load when a block names an effect no recipe ships (`effect.recipe_unknown`),
  which is what makes "effects are data" a check instead of a claim: delete the row and the paper
  says which block lost its look.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CODE, CuratedModel, JsonScalar

#: The measured stamps the engine owns. Each is a procedure, not a look: it reads the style's
#: own rows and the item's facts and writes plan fields. A new *measure* is code; a new
#: combination of these is a recipe row.
RecipeStamp = Literal["chord", "scrim", "numeral_fill", "bleed"]

#: The fields a recipe may set to a constant, with the value the style states.
SetField = Literal["role", "tone", "z", "opacity", "blend", "stroke_only", "writing_mode"]


class StampStep(CuratedModel):
    """One measured stamp, run in the recipe's order."""

    stamp: RecipeStamp


class SetStep(CuratedModel):
    """One constant write: a field a recipe sets, and the value it sets."""

    set_field: SetField
    value: JsonScalar


class EffectRecipe(CuratedModel):
    """One named combination: the ordered steps a block's effect runs."""

    recipe_id: str = Field(min_length=1, pattern=CODE)
    steps: tuple[StampStep | SetStep, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _one_of_each_step(self) -> Self:
        """One rule: a recipe runs each stamp once and sets each field once."""
        stamps = [step.stamp for step in self.steps if isinstance(step, StampStep)]
        if len(set(stamps)) != len(stamps):
            raise ValueError(f"recipe {self.recipe_id!r} states a stamp twice")
        fields = [step.set_field for step in self.steps if isinstance(step, SetStep)]
        if len(set(fields)) != len(fields):
            raise ValueError(f"recipe {self.recipe_id!r} sets a field twice")
        return self


class EffectRecipeSheet(CuratedModel):
    """One style fragment: the recipes it ships, keyed by the id a block names."""

    effect_recipes: dict[str, EffectRecipe] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _the_key_is_the_id(self) -> Self:
        """One rule: a recipe's key is its own id, so a block's word finds one recipe."""
        for key, recipe in self.effect_recipes.items():
            if key != recipe.recipe_id:
                raise ValueError(f"effect {key!r} states the id {recipe.recipe_id!r}")
        return self

    def check_blocks(self, blocks: dict[str, object]) -> None:
        """Every effect a block names must be a recipe this sheet ships.

        The refusal names both the block and the effect: a designer who deletes or renames a
        row learns which page lost its look, from the load, before a compose.
        """
        from .block_language import Block

        for name, block in blocks.items():
            if not isinstance(block, Block):
                continue
            for effect in _effects_in(block):
                if effect not in self.effect_recipes:
                    raise ValueError(f"effect.recipe_unknown: block {name!r} names {effect!r}")


def _effects_in(block: object) -> list[str]:
    """Every effect id a block names, at any depth."""
    from .block_language import Primitive

    found: list[str] = []

    def walk(primitive: Primitive) -> None:
        found.extend(primitive.effects)
        for child in primitive.children:
            walk(child)

    if hasattr(block, "primitives"):
        for one in block.primitives:  # type: ignore[attr-defined]
            walk(one)
    return found


__all__ = [
    "EffectRecipe",
    "EffectRecipeSheet",
    "RecipeStamp",
    "SetField",
    "SetStep",
    "StampStep",
]
