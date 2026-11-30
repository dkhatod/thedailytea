"""Style-owned page recipes: how a routed form owns pages, as data.

A recipe names no item, section or department. It states the page ownership, the
bounds a fit may not pass, the predicates that admit it and the crop rule's
target. Flow compiles the same record for any route that names it; the next
department adds a row here, never a branch in the composer (build rule).
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CODE, CuratedModel
from .form_route import FACT_PATHS, FormPredicate


class FormRecipe(CuratedModel):
    """One arrangement recipe a style route may draw."""

    recipe_id: str = Field(min_length=1, pattern=CODE)
    owner: Literal["one_feature", "shared", "none"]
    lead_max_pages: int = Field(default=2, ge=1)
    feature_max_pages: int = Field(default=1, ge=1)
    requires: tuple[FormPredicate, ...] = ()
    fallback: Literal["shared", "skip"] = "shared"
    crop_target_aspect: str | None = None
    #: Named blocks in `style.blocks`. The recipe names no item and no pixel.
    composition: str | None = None
    follow_composition: str | None = None
    wall_composition: str | None = None
    body_opening_block: str | None = None
    kicker_type: str = Field(default="label", min_length=1)
    #: A lead spread can print on the paper's stock or on its own cream ground.
    lead_stock: bool = True

    @model_validator(mode="after")
    def _paths_are_typed(self) -> Self:
        for predicate in self.requires:
            if predicate.path not in FACT_PATHS:
                raise ValueError(f"a recipe names an untyped fact path: {predicate.path!r}")
        if self.crop_target_aspect is not None and ":" not in self.crop_target_aspect:
            raise ValueError("a crop target states a width:height aspect")
        return self


type FormRecipes = dict[str, FormRecipe]
