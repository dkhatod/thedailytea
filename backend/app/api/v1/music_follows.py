from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.api.session_token import session_write_token
from app.core.auth.service import AuthenticatedUser
from app.core.music_follows import ArtistSnapshot, MusicFollows
from app.schemas.music_follows import (
    MusicFollowOutput,
    MusicFollowsDocument,
    MusicFollowsInput,
    MusicFollowsResponse,
    MusicImportArtist,
    MusicImportCandidate,
    MusicImportCommitRequest,
    MusicImportResolveRequest,
    MusicImportResolveResponse,
    MusicImportRow,
)
from app.services import music_follows as service
from app.services.musicbrainz import MusicBrainzClient

router = APIRouter(prefix="/v1/me", tags=["account"], dependencies=[Depends(require_same_origin)])


def _document(follows: MusicFollows) -> MusicFollowsDocument:
    return MusicFollowsDocument(
        schema=1,
        artists=[
            MusicFollowOutput(
                mbid=row.mbid,
                name=row.name,
                disambiguation=row.disambiguation,
                added_via=row.added_via,
                added_at=row.added_at,
            )
            for row in follows.artists
        ],
    )


def _response(user_id, token: str, saved: bool, follows: MusicFollows) -> MusicFollowsResponse:
    return MusicFollowsResponse(
        user_id=user_id, write_token=token, saved=saved, follows=_document(follows)
    )


def _require_token(request: Request) -> str:
    expected = session_write_token(request, b"music-follows-write-v1")
    supplied = request.headers.get("X-Music-Follows-Token", "")
    if not supplied.isascii() or not hmac.compare_digest(supplied, expected):
        raise service.MusicFollowsSessionMismatchError()
    return expected


def _brainz(request: Request, http) -> MusicBrainzClient:
    return MusicBrainzClient(
        http=http,
        user_agent=request.app.state.settings.musicbrainz_user_agent,
        pacer=request.app.state.musicbrainz_pacer,
    )


@router.get("/music-follows", response_model=MusicFollowsResponse)
async def read_follows(
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MusicFollowsResponse:
    saved, follows = await service.read_follows(session, user_id=user.id)
    response.headers["Cache-Control"] = "private, no-store"
    token = session_write_token(request, b"music-follows-write-v1")
    return _response(user.id, token, saved, follows)


@router.put(
    "/music-follows",
    response_model=MusicFollowsResponse,
    responses={409: {"description": "Missing or invalid music follows session token"}},
    openapi_extra={
        "parameters": [
            {
                "name": "X-Music-Follows-Token",
                "in": "header",
                "required": True,
                "schema": {"type": "string"},
                "description": "Write token returned by a music follows GET for this session.",
            }
        ]
    },
)
async def save_follows(
    payload: MusicFollowsInput,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MusicFollowsResponse:
    token = _require_token(request)
    inputs = [
        ArtistSnapshot(mbid=item.mbid, name=item.name, disambiguation=item.disambiguation)
        for item in payload.artists
    ]
    follows = await service.replace_follows(
        session, user_id=user.id, inputs=inputs, now=request.app.state.clock.now()
    )
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return _response(user.id, token, True, follows)


@router.post("/music-follows/import/resolve", response_model=MusicImportResolveResponse)
async def resolve_follows_import(
    payload: MusicImportResolveRequest,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
) -> MusicImportResolveResponse:
    async with request.app.state.musicbrainz_http_factory() as http:
        client = _brainz(request, http)
        rows = await service.resolve_import(payload.text, payload.format, client=client)
    response.headers["Cache-Control"] = "private, no-store"
    return MusicImportResolveResponse(
        rows=[
            MusicImportRow(
                line=row.line,
                raw=row.raw,
                name=row.name,
                mbid=row.mbid,
                status=row.status,
                candidates=[
                    MusicImportCandidate(
                        mbid=candidate.mbid,
                        name=candidate.name,
                        disambiguation=candidate.disambiguation,
                        type=candidate.artist_type,
                        country=candidate.country,
                        begin=candidate.begin,
                        score=candidate.score,
                    )
                    for candidate in row.candidates
                ],
                artist=(
                    MusicImportArtist(
                        mbid=row.artist.mbid,
                        name=row.artist.name,
                        disambiguation=row.artist.disambiguation,
                    )
                    if row.artist is not None
                    else None
                ),
                redirected_from=row.redirected_from,
                reason=row.reason,
            )
            for row in rows
        ]
    )


@router.post(
    "/music-follows/import/commit",
    response_model=MusicFollowsResponse,
    responses={409: {"description": "Missing or invalid music follows session token"}},
    openapi_extra={
        "parameters": [
            {
                "name": "X-Music-Follows-Token",
                "in": "header",
                "required": True,
                "schema": {"type": "string"},
                "description": "Write token returned by a music follows GET for this session.",
            }
        ]
    },
)
async def commit_follows_import(
    payload: MusicImportCommitRequest,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> MusicFollowsResponse:
    token = _require_token(request)
    async with request.app.state.musicbrainz_http_factory() as http:
        client = _brainz(request, http)
        follows = await service.commit_import(
            session,
            user_id=user.id,
            mbids=payload.mbids,
            client=client,
            now=request.app.state.clock.now(),
        )
    await session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return _response(user.id, token, True, follows)
