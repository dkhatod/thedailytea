"""Reader settings routes (docs/auth-and-api.md §4, reader-rebuild-design.md Persistence, ADR-0014).

`GET /v1/reader/prefs` answers with the reader's settings, or the defaults when
they have never saved any. `PUT` replaces them. The scope is the session: there
is no user id in the path, so no request can name another reader's row.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.schemas.reader import ReaderPrefsPayload
from app.services import reader as reader_service

router = APIRouter(
    prefix="/v1/reader", tags=["reader"], dependencies=[Depends(require_same_origin)]
)


@router.get("/prefs", response_model=ReaderPrefsPayload)
async def read_prefs(
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReaderPrefsPayload:
    request.state.audit_user = str(user.id)
    return ReaderPrefsPayload.from_prefs(await reader_service.read_prefs(session, user_id=user.id))


@router.put("/prefs", response_model=ReaderPrefsPayload)
async def save_prefs(
    payload: ReaderPrefsPayload,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReaderPrefsPayload:
    request.state.audit_user = str(user.id)
    # The caller owns the transaction, so the service does not commit.
    saved = await reader_service.save_prefs(session, user_id=user.id, prefs=payload.to_prefs())
    await session.commit()
    return ReaderPrefsPayload.from_prefs(saved)
