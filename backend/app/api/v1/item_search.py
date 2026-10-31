"""Read-only account-wide discovery of stored reading (ADR-0028)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth.service import AuthenticatedUser
from app.schemas.item_search import ItemSearchRequest, ItemSearchResponse
from app.services import item_search as service

router = APIRouter(prefix="/v1", tags=["items"], dependencies=[Depends(require_same_origin)])


@router.post("/items/search", response_model=ItemSearchResponse)
async def search_items(
    body: ItemSearchRequest,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ItemSearchResponse:
    request.state.audit_user = str(user.id)
    result = await service.search(session, user_id=user.id, request=body)
    response.headers["Cache-Control"] = "private, no-store"
    return result
