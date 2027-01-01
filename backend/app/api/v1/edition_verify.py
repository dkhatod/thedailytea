"""Owner-scoped verification and derived provenance for a frozen edition."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.schemas.edition_verify import EditionProvenanceResponse, EditionVerifyResponse
from app.services.edition_artifacts import provenance_view, verify_edition_artifacts

router = APIRouter(dependencies=[Depends(require_same_origin)])


class EditionNotFound(AppError):
    code = "not_found"
    http_status = 404


@router.get("/editions/{edition_id}/verify", response_model=EditionVerifyResponse)
async def get_edition_verify(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> EditionVerifyResponse:
    report = await verify_edition_artifacts(session, user_id=user.id, edition_id=edition_id)
    if report is None:
        raise EditionNotFound()
    return EditionVerifyResponse.model_validate(report)


@router.get("/editions/{edition_id}/provenance", response_model=EditionProvenanceResponse)
async def get_edition_provenance(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> EditionProvenanceResponse:
    view = await provenance_view(session, user_id=user.id, edition_id=edition_id)
    if view is None:
        raise EditionNotFound()
    return EditionProvenanceResponse.model_validate(view)
