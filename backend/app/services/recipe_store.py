"""Saved recipe rows: list, create, update, and delete (ADR-0069)."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.recipes import RecipeRepository, RecipeRow
from app.services.recipe_document import (
    RecipeNameTakenError,
    clean_recipe_name,
    validate_recipe,
)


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
