"""Paper settings v5 routes (ADR-0126): one Library page, one source link, Memory.

The routes stay thin: the service owns the paper scope and the repository owns
the SQL. Each mutation commits here; the service never does. Another reader's
paper or source is a 404, never a 403.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin, require_user
from app.api.v1.source_shapes import (
    LibraryCountOut,
    LibraryPageOut,
    LibrarySourceOut,
    LibrarySummaryOut,
    MemoryOut,
    PaperSourceChange,
    PaperSourceOut,
)
from app.core.auth.service import AuthenticatedUser
from app.services.paper_library import (
    change_source,
    forget,
    list_library,
    memory,
    remove_source,
)

router = APIRouter(
    prefix="/v1", tags=["paper settings"], dependencies=[Depends(require_same_origin)]
)


@router.get("/profiles/{profile_id}/library/sources", response_model=LibraryPageOut)
async def get_library_sources(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    q: str = Query(default="", max_length=100),
    desk: str | None = Query(default=None, max_length=128),
    kind: str | None = Query(default=None, max_length=128),
    bundle: str | None = Query(default=None, max_length=200),
    changed: bool = Query(default=False),
    failing: bool = Query(default=False),
    quiet: bool = Query(default=False),
    all_sources: bool = Query(default=False),
    after_name: str = Query(default="", max_length=200),
    after_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
) -> LibraryPageOut:
    """One keyset page of this paper's Library, with counts for the scope.

    The page is sorted on `lower(name), id`, so the cursor is the lowercased
    name of the last row. `all_sources` reaches the whole account; the link
    fields still describe this paper.
    """
    result = await list_library(
        session,
        user_id=user.id,
        profile_id=profile_id,
        q=q,
        desk=desk,
        kind=kind,
        bundle=bundle,
        changed=changed,
        failing=failing,
        quiet=quiet,
        all_sources=all_sources,
        after_name=after_name,
        after_id=after_id,
        limit=limit,
    )
    items = [
        LibrarySourceOut(
            id=source.id,
            name=source.name,
            alias=source.alias,
            in_paper=source.in_paper,
            desk=source.desk,
            treatment=source.treatment,
            muted=source.muted,
            kinds=source.kinds,
            tags=source.tags,
            health=source.health,
            failing=source.failing,
            quiet=source.quiet,
            changed=source.changed,
        )
        for source in result.page.items
    ]
    last = result.page.items[-1] if len(result.page.items) == limit else None
    summary = result.summary
    return LibraryPageOut(
        items=items,
        total=result.page.total,
        next_name=last.name.lower() if last else None,
        next_id=last.id if last else None,
        summary=LibrarySummaryOut(
            total=summary.total,
            in_paper=summary.in_paper,
            changed=summary.changed,
            failing=summary.failing,
            quiet=summary.quiet,
            by_desk=[LibraryCountOut(key=c.key, count=c.count) for c in summary.by_desk],
            by_kind=[LibraryCountOut(key=c.key, count=c.count) for c in summary.by_kind],
        ),
    )


@router.put("/profiles/{profile_id}/sources/{source_id}", response_model=PaperSourceOut)
async def put_paper_source(
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    body: PaperSourceChange,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperSourceOut:
    """Change one source on one paper. A key left out keeps its stored value.

    Only the keys the reader sent reach the service, so `None` clears a field
    while an omission does not. The service rejects an unknown treatment; the
    paper and source are scoped by the caller's user id.
    """
    changes: dict[str, object] = {
        name: getattr(body, name)
        for name in ("desk", "treatment", "muted")
        if name in body.model_fields_set
    }
    try:
        link = await change_source(
            session,
            user_id=user.id,
            profile_id=profile_id,
            source_id=source_id,
            **changes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await session.commit()
    return PaperSourceOut(
        source_id=link.source_id,
        profile_id=link.profile_id,
        alias=link.alias,
        desk=link.desk,
        treatment=link.treatment,
        muted=link.muted,
    )


@router.delete("/profiles/{profile_id}/sources/{source_id}", status_code=204)
async def delete_paper_source(
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Remove this paper's link. The account keeps the source."""
    await remove_source(session, user_id=user.id, profile_id=profile_id, source_id=source_id)
    await session.commit()
    return Response(status_code=204)


@router.get("/profiles/{profile_id}/memory", response_model=MemoryOut)
async def get_paper_memory(
    profile_id: uuid.UUID,
    request: Request,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryOut:
    """This paper's recent editions and this reader's opens, never another paper's."""
    request.state.audit_user = str(user.id)
    report = await memory(session, user_id=user.id, profile_id=profile_id)
    return MemoryOut(placed=report.placed, opened=report.opened, editions=report.editions)


@router.delete("/profiles/{profile_id}/memory", status_code=204)
async def forget_paper_what_i_opened(
    profile_id: uuid.UUID,
    request: Request,
    user: AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Forget this reader's opens in this paper; printed editions are untouched."""
    request.state.audit_user = str(user.id)
    await forget(session, user_id=user.id, profile_id=profile_id)
    await session.commit()
