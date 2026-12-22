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

from app.repositories.recipes import RecipeRepository
from app.services.recipe_document import RECIPE_NAME_MAX as RECIPE_NAME_MAX
from app.services.recipe_document import InvalidRecipeError as InvalidRecipeError
from app.services.recipe_document import RecipeNameTakenError as RecipeNameTakenError
from app.services.recipe_document import clean_recipe_name
from app.services.sources import FollowResult, add_configured

WEB_RECIPE_PLUGIN = "web_recipe"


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
