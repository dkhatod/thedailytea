"""A reader's saved web recipes (ADR-0069).

A recipe is data, not code. The API validates it before it stores it, lists
only the caller's recipes, and deletes only the caller's recipe. Installing a
recipe lives on the sources route, where the existing configured-source path
already owns source creation.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.recipe_preview import preview_recipe
from app.services.recipes import (
    RECIPE_NAME_MAX,
    create_recipe,
    delete_recipe,
    list_recipes,
    update_recipe,
)
from app.services.throttle import check_rate

router = APIRouter(prefix="/v1", tags=["recipes"], dependencies=[Depends(require_same_origin)])

# A preview is one outbound read. Plenty for building a recipe, not a crawler.
RECIPE_PREVIEWS_PER_HOUR = 60


class RecipeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=RECIPE_NAME_MAX)
    recipe: dict[str, Any]


class RecipePatch(BaseModel):
    """A partial edit. The fields that are absent keep their stored value."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=RECIPE_NAME_MAX)
    recipe: dict[str, Any] | None = None


class RecipeOut(BaseModel):
    id: uuid.UUID
    name: str
    recipe: dict[str, Any]
    created_at: dt.datetime
    updated_at: dt.datetime


class RecipePreviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe: dict[str, Any]


class RecipePreviewItemOut(BaseModel):
    title: str
    url: str
    body_text: str
    summary: str
    author: str
    published_at: str
    image: str
    found: dict[str, bool]


class RecipePreviewOut(BaseModel):
    page_url: str
    status: int
    mode: Literal["http", "render"]
    fetched_at: str
    elapsed_ms: int
    item_count: int
    items: list[RecipePreviewItemOut]
    fields: list[str]


@router.get("/recipes", response_model=list[RecipeOut])
async def get_recipes(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[RecipeOut]:
    rows = await list_recipes(session, user_id=user.id)
    return [
        RecipeOut(
            id=row.id,
            name=row.name,
            recipe=row.recipe,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.post("/recipes", status_code=201, response_model=RecipeOut)
async def post_recipe(
    body: RecipeIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> RecipeOut:
    row = await create_recipe(session, user_id=user.id, name=body.name, recipe=body.recipe)
    await session.commit()
    return RecipeOut(
        id=row.id,
        name=row.name,
        recipe=row.recipe,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post("/recipes/preview", response_model=RecipePreviewOut)
async def post_recipe_preview(
    body: RecipePreviewIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> RecipePreviewOut:
    """Fetch a recipe once and show what its selectors read. Nothing is stored."""
    await check_rate(
        session,
        scope="recipe_preview",
        subject=str(user.id),
        limit=RECIPE_PREVIEWS_PER_HOUR,
    )
    await session.commit()
    result = await preview_recipe(body.recipe)
    return RecipePreviewOut(**result)


@router.patch("/recipes/{recipe_id}", response_model=RecipeOut)
async def patch_recipe(
    recipe_id: uuid.UUID,
    body: RecipePatch,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> RecipeOut:
    row = await update_recipe(
        session,
        user_id=user.id,
        recipe_id=recipe_id,
        name=body.name,
        recipe=body.recipe,
    )
    await session.commit()
    return RecipeOut(
        id=row.id,
        name=row.name,
        recipe=row.recipe,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.delete("/recipes/{recipe_id}", status_code=204)
async def remove_recipe(
    recipe_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await delete_recipe(session, user_id=user.id, recipe_id=recipe_id)
    await session.commit()
    return Response(status_code=204)
