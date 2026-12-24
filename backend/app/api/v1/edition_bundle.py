"""Owner-scoped portable edition bundle download."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.services.edition_bundle import export_edition_bundle

router = APIRouter(dependencies=[Depends(require_same_origin)])


class EditionBundleNotFound(AppError):
    code = "not_found"
    http_status = 404


@router.get(
    "/editions/{edition_id}/bundle",
    response_class=Response,
    responses={
        200: {
            "description": "A self-contained offline reading bundle for one frozen edition.",
            "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def get_edition_bundle(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    bundle = await export_edition_bundle(session, user_id=user.id, edition_id=edition_id)
    if bundle is None:
        raise EditionBundleNotFound("edition bundle")
    return Response(
        content=bundle.body,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{bundle.filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
