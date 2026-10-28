"""Notebook source inspection without edition recomposition (ADR-0027)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.schemas.item_versions import ItemVersionOut
from app.services import item_versions as service

router = APIRouter(
    prefix="/v1", tags=["item-versions"], dependencies=[Depends(require_same_origin)]
)


@router.get("/item-versions/{item_version_id}", response_model=ItemVersionOut)
async def get_version(
    item_version_id: uuid.UUID,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ItemVersionOut:
    request.state.audit_user = str(user.id)
    row = await service.get_version(session, user_id=user.id, version_id=item_version_id)
    response.headers["Cache-Control"] = "private, no-store"
    return ItemVersionOut.model_validate(row)


@router.get("/items/{item_id}/latest-version", response_model=ItemVersionOut)
async def latest_version(
    item_id: uuid.UUID,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ItemVersionOut:
    request.state.audit_user = str(user.id)
    row = await service.latest_version(session, user_id=user.id, item_id=item_id)
    response.headers["Cache-Control"] = "private, no-store"
    return ItemVersionOut.model_validate(row)
