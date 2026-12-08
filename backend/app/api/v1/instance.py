"""The instance's connected-account app, set from the app rather than a shell.

ADR-0118 put the Spotify app's client id and secret in the environment, so the
only writer was an operator with shell access and `.env` on the host. ADR-0128
moved the values into `instance_secrets`, encrypted, and these routes are the
in-app writer: an **admin** may store or clear them from the Spotify card.

Two routes, both admin-only, both writing through `app.services.instance_app` —
the same service the ops command uses, so the validation and the encryption are
one implementation. There is no GET here: the card already reads
`GET /v1/connections/providers`, which answers whether Connect is offered, the
masked client id, and the redirect URI to register. One read, one answer.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, get_settings, require_same_origin
from app.api.roles import require_admin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.services import instance_app

router = APIRouter(
    prefix="/v1/instance", tags=["instance"], dependencies=[Depends(require_same_origin)]
)


class ConnectedAppIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(min_length=1, max_length=200)
    # A password: bounded like one, never logged, never echoed back.
    client_secret: str = Field(min_length=1, max_length=200)
    # The browser's own address for the app, so the redirect matches what it typed.
    public_base_url: str = Field(min_length=1, max_length=300)


@router.put("/connected-app", status_code=204)
async def put_connected_app(
    body: ConnectedAppIn,
    user: AuthenticatedUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Store the app, encrypted. An admin's act: it is one credential for everyone."""
    await instance_app.save(
        session,
        actor_id=user.id,
        client_id=body.client_id,
        client_secret=body.client_secret,
        public_base_url=body.public_base_url,
        settings=settings,
    )
    await session.commit()
    return Response(status_code=204)


@router.delete("/connected-app", status_code=204)
async def delete_connected_app(
    user: AuthenticatedUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Forget the stored app; the environment, if it sets one, is in force again."""
    await instance_app.clear(session)
    await session.commit()
    return Response(status_code=204)
