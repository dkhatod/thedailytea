"""Notes and the material they keep (ADR-0025, docs/data-model.md §9).

A note belongs to the reader who wrote it. There is no user id in any path, so no
request can name someone else's note, and another reader's id answers 404 rather
than 403 (`docs/auth-and-api.md`).

Keeping is `PUT` and releasing is `DELETE`, because a keep is idempotent: the
reader pressing the button twice must not create a second pin or a failure.

Kept material is its own `GET` rather than a field on every note. A notebook list
of fifty notes should not carry fifty sets of ids the list does not draw.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.schemas.notes import (
    KeptMarkOut,
    KeptOut,
    KeptSourceOut,
    NoteCreate,
    NoteList,
    NoteOut,
    NotePatch,
)
from app.services import notes as note_service

router = APIRouter(prefix="/v1", tags=["notes"], dependencies=[Depends(require_same_origin)])


@router.get("/notes", response_model=NoteList)
async def list_notes(
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NoteList:
    request.state.audit_user = str(user.id)
    rows = await note_service.list_notes(session, user_id=user.id)
    return NoteList(items=[NoteOut.from_row(row) for row in rows])


@router.post("/notes", response_model=NoteOut, status_code=201)
async def create_note(
    payload: NoteCreate,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NoteOut:
    request.state.audit_user = str(user.id)
    row = await note_service.create_note(
        session,
        user_id=user.id,
        title=payload.title,
        body=payload.body,
        properties=payload.properties,
    )
    await session.commit()
    return NoteOut.from_row(row)


@router.get("/notes/{note_id}", response_model=NoteOut)
async def get_note(
    note_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NoteOut:
    request.state.audit_user = str(user.id)
    row = await note_service.get_note(session, user_id=user.id, note_id=note_id)
    return NoteOut.from_row(row)


@router.patch("/notes/{note_id}", response_model=NoteOut)
async def edit_note(
    note_id: uuid.UUID,
    payload: NotePatch,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> NoteOut:
    request.state.audit_user = str(user.id)
    row = await note_service.edit_note(
        session,
        user_id=user.id,
        note_id=note_id,
        title=payload.title,
        body=payload.body,
        properties=payload.properties,
    )
    await session.commit()
    return NoteOut.from_row(row)


@router.delete("/notes/{note_id}", status_code=204)
async def delete_note(
    note_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.delete_note(session, user_id=user.id, note_id=note_id)
    await session.commit()


@router.get("/notes/{note_id}/kept", response_model=KeptOut)
async def kept_material(
    note_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> KeptOut:
    request.state.audit_user = str(user.id)
    kept = await note_service.kept_material(session, user_id=user.id, note_id=note_id)
    return KeptOut(
        marks=[KeptMarkOut.from_row(row) for row in kept.marks],
        sources=[KeptSourceOut.from_row(row) for row in kept.sources],
        aside=kept.aside,
    )


@router.put("/notes/{note_id}/marks/{highlight_id}", status_code=204)
async def keep_mark(
    note_id: uuid.UUID,
    highlight_id: uuid.UUID,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.keep_mark(
        session, user_id=user.id, note_id=note_id, highlight_id=highlight_id
    )
    await session.commit()
    response.headers["Location"] = f"/v1/notes/{note_id}/kept"


@router.delete("/notes/{note_id}/marks/{highlight_id}", status_code=204)
async def unkeep_mark(
    note_id: uuid.UUID,
    highlight_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.unkeep_mark(
        session, user_id=user.id, note_id=note_id, highlight_id=highlight_id
    )
    await session.commit()


@router.put("/notes/{note_id}/sources/{item_id}", status_code=204)
async def keep_source(
    note_id: uuid.UUID,
    item_id: uuid.UUID,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.keep_source(session, user_id=user.id, note_id=note_id, item_id=item_id)
    await session.commit()
    response.headers["Location"] = f"/v1/notes/{note_id}/kept"


@router.delete("/notes/{note_id}/sources/{item_id}", status_code=204)
async def unkeep_source(
    note_id: uuid.UUID,
    item_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.unkeep_source(session, user_id=user.id, note_id=note_id, item_id=item_id)
    await session.commit()


@router.put("/notes/{note_id}/aside/{highlight_id}", status_code=204)
async def set_aside(
    note_id: uuid.UUID,
    highlight_id: uuid.UUID,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.set_aside(
        session, user_id=user.id, note_id=note_id, highlight_id=highlight_id
    )
    await session.commit()
    response.headers["Location"] = f"/v1/notes/{note_id}/kept"


@router.delete("/notes/{note_id}/aside/{highlight_id}", status_code=204)
async def clear_aside(
    note_id: uuid.UUID,
    highlight_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await note_service.clear_aside(
        session, user_id=user.id, note_id=note_id, highlight_id=highlight_id
    )
    await session.commit()
