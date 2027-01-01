"""Starter-source catalog route for onboarding suggestions."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import current_user, require_same_origin
from app.api.v1.onboarding_shapes import StarterSourceResponse
from app.core.auth.service import AuthenticatedUser
from app.services.onboarding_setup import starter_catalog

router = APIRouter(dependencies=[Depends(require_same_origin)])


@router.get("/onboarding/catalog", response_model=list[StarterSourceResponse])
async def get_onboarding_catalog(
    user: AuthenticatedUser = Depends(current_user),
) -> list[StarterSourceResponse]:
    """The starter catalog: suggestions for the add field, not a requirement."""
    return [
        StarterSourceResponse(
            alias=source.alias,
            name=source.name,
            genre=source.genre,
            description=source.description,
            feed_url=source.feed_url,
            plugin_id=source.plugin_id,
            config=source.config,
        )
        for source in starter_catalog()
    ]
