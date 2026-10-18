"""Reader settings routes (docs/reader-design.md §12, ADR-0014).

`GET /v1/reader/prefs` answers with the reader's settings, or the defaults when
they have never saved any. `PUT` replaces them. The scope is the session: there
is no user id in the path, so no request can name another reader's row.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.repositories.reader import ReaderPrefsRepository
from app.schemas.reader import ReaderPrefsPayload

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
    prefs = await ReaderPrefsRepository(session, user_id=user.id).get()
    return ReaderPrefsPayload.from_prefs(prefs)


@router.put("/prefs", response_model=ReaderPrefsPayload)
async def save_prefs(
    payload: ReaderPrefsPayload,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReaderPrefsPayload:
    request.state.audit_user = str(user.id)
    repository = ReaderPrefsRepository(session, user_id=user.id)
    saved = await repository.save(payload.to_prefs())
    await session.commit()
    return ReaderPrefsPayload.from_prefs(saved)
