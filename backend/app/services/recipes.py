"""Saved recipes and their install path (ADR-0069).

A recipe is data a reader can save and reuse. Installing one creates a normal
`web_recipe` source through the same `add_configured` path every configured
plugin uses, so there is no second source-install implementation. The document
and name rules live in `app.services.recipe_document` and are re-exported here.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.recipes import RecipeRepository, RecipeRow
from app.services.recipe_document import RECIPE_NAME_MAX as RECIPE_NAME_MAX
from app.services.recipe_document import InvalidRecipeError as InvalidRecipeError
from app.services.recipe_document import RecipeNameTakenError as RecipeNameTakenError
from app.services.recipe_document import clean_recipe_name, validate_recipe
from app.services.sources import FollowResult, add_configured

WEB_RECIPE_PLUGIN = "web_recipe"


async def list_recipes(session: AsyncSession, *, user_id: uuid.UUID) -> list[RecipeRow]:
    return await RecipeRepository(session, user_id=user_id).list()


async def create_recipe(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    recipe: object,
) -> RecipeRow:
    clean_name = clean_recipe_name(name)
    stored = await RecipeRepository(session, user_id=user_id).create(
        name=clean_name, recipe=validate_recipe(recipe)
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
        clean_name = clean_recipe_name(name)
        if await repository.name_taken(clean_name, exclude_id=recipe_id):
            raise RecipeNameTakenError()
    stored = current.recipe if recipe is None else validate_recipe(recipe)
    return await repository.update(recipe_id, name=clean_name, recipe=stored)


async def delete_recipe(session: AsyncSession, *, user_id: uuid.UUID, recipe_id: uuid.UUID) -> None:
    await RecipeRepository(session, user_id=user_id).delete(recipe_id)


async def install_recipe(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    now: datetime,
    recipe_id: uuid.UUID,
    profile_id: uuid.UUID | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
) -> FollowResult:
    """Create a `web_recipe` source from a saved recipe."""
    row = await RecipeRepository(session, user_id=user_id).get(recipe_id)
    source_name = clean_recipe_name(name or row.name)
    return await add_configured(
        session,
        user_id=user_id,
        now=now,
        plugin_id=WEB_RECIPE_PLUGIN,
        config=row.recipe,
        profile_id=profile_id,
        name=source_name,
        tags=tags,
    )
