"""What a recipe document and its name may be (ADR-0069).

A recipe is data a reader can save and reuse, and the `web_recipe` plugin is the
only thing that knows what its config may hold. These rules are the one door
every saved or installed recipe passes through, so a document or a name refused
at create is refused in the same words at edit and at install. The saved-recipe
lifecycle lives in `app.services.recipes`, which re-exports these names.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import AppError
from app.core.nul import nul_errors
from thedailytea_sdk.recipe import recipe_from_config
from thedailytea_sdk.sdk import TypedFailure

RECIPE_NAME_MAX = 80


class InvalidRecipeError(AppError):
    code = "invalid_recipe"
    http_status = 422

    def __init__(self, detail: str, errors: list[dict[str, str]] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        # Per-field `{field, code}` faults, when the refusal is about a
        # place in the document (a NUL byte). The value is never reported.
        if errors is not None:
            self.errors = errors


class RecipeNameTakenError(AppError):
    code = "recipe_name_taken"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("a recipe with that name already exists")


def validate_recipe(recipe: object) -> dict[str, Any]:
    """The recipe document the plugin accepts, or the refusal that says why not."""
    if not isinstance(recipe, dict):
        raise InvalidRecipeError("recipe must be an object")
    nul_fields = nul_errors(recipe)
    if nul_fields:
        raise InvalidRecipeError("a recipe cannot contain a NUL byte", nul_fields)
    checked = recipe_from_config(recipe)
    if isinstance(checked, TypedFailure):
        raise InvalidRecipeError(checked.detail)
    return recipe


def clean_recipe_name(name: str) -> str:
    """A name to store: trimmed, 1-80 characters, and no NUL byte for Postgres."""
    clean_name = name.strip()
    if not clean_name or len(clean_name) > RECIPE_NAME_MAX:
        raise InvalidRecipeError("name must be 1-80 characters")
    if "\x00" in clean_name:
        raise InvalidRecipeError("a recipe name cannot contain a NUL byte")
    return clean_name
