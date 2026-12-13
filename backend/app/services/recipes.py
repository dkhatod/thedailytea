"""Saved recipes and their install path (ADR-0069).

A recipe is data a reader can save and reuse. Installing one creates a normal
`web_recipe` source through the same `add_configured` path every configured
plugin uses, so there is no second source-install implementation.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.nul import nul_errors
from app.plugins.recipe import recipe_from_config
from app.plugins.sdk import TypedFailure
from app.repositories.recipes import RecipeRepository, RecipeRow
from app.services.sources import FollowResult, add_configured

RECIPE_NAME_MAX = 80
WEB_RECIPE_PLUGIN = "web_recipe"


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


def _validated(recipe: object) -> dict[str, Any]:
    if not isinstance(recipe, dict):
        raise InvalidRecipeError("recipe must be an object")
    nul_fields = nul_errors(recipe)
    if nul_fields:
        raise InvalidRecipeError("a recipe cannot contain a NUL byte", nul_fields)
    checked = recipe_from_config(recipe)
    if isinstance(checked, TypedFailure):
        raise InvalidRecipeError(checked.detail)
    return recipe


async def list_recipes(session: AsyncSession, *, user_id: uuid.UUID) -> list[RecipeRow]:
    return await RecipeRepository(session, user_id=user_id).list()


async def create_recipe(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    recipe: object,
) -> RecipeRow:
    clean_name = name.strip()
    if not clean_name or len(clean_name) > RECIPE_NAME_MAX:
        raise InvalidRecipeError("name must be 1-80 characters")
    if "\x00" in clean_name:
        raise InvalidRecipeError("a recipe name cannot contain a NUL byte")
    stored = await RecipeRepository(session, user_id=user_id).create(
        name=clean_name, recipe=_validated(recipe)
    )
    if stored is None:
        raise RecipeNameTakenError()
    return stored


async def update_recipe(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    recipe_id: uuid.UUID,
    name: str | None = None,
    recipe: object | None = None,
) -> RecipeRow:
    """Rewrite only the parts the reader sent. A missing name or recipe is kept."""
    repository = RecipeRepository(session, user_id=user_id)
    current = await repository.get(recipe_id)
    clean_name = current.name
    if name is not None:
        clean_name = name.strip()
        if not clean_name or len(clean_name) > RECIPE_NAME_MAX:
            raise InvalidRecipeError("name must be 1-80 characters")
        if "\x00" in clean_name:
            raise InvalidRecipeError("a recipe name cannot contain a NUL byte")
        if await repository.name_taken(clean_name, exclude_id=recipe_id):
            raise RecipeNameTakenError()
    stored = current.recipe if recipe is None else _validated(recipe)
    return await repository.update(recipe_id, name=clean_name, recipe=stored)


async def delete_recipe(session: AsyncSession, *, user_id: uuid.UUID, recipe_id: uuid.UUID) -> None:
    await RecipeRepository(session, user_id=user_id).delete(recipe_id)


async def install_recipe(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    recipe_id: uuid.UUID,
    profile_id: uuid.UUID | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> FollowResult:
    """Create a `web_recipe` source from a saved recipe."""
    row = await RecipeRepository(session, user_id=user_id).get(recipe_id)
    source_name = (name or row.name).strip()
    if not source_name or len(source_name) > RECIPE_NAME_MAX:
        raise InvalidRecipeError("name must be 1-80 characters")
    if "\x00" in source_name:
        raise InvalidRecipeError("a recipe name cannot contain a NUL byte")
    return await add_configured(
        session,
        user_id=user_id,
        plugin_id=WEB_RECIPE_PLUGIN,
        config=row.recipe,
        profile_id=profile_id,
        name=source_name,
        tags=tags,
    )
