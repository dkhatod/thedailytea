"""Non-mutating feed/URL discovery preview, behind the account fetch policy."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.feed_discovery import discover_feeds_for_user
from app.services.throttle import check_rate

router = APIRouter(prefix="/v1", tags=["discovery"], dependencies=[Depends(require_same_origin)])

DISCOVERY_PER_HOUR = 30


class DiscoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2048)


class DiscoverySampleOut(BaseModel):
    title: str
    url: str
    published_at: str | None


class DiscoveryCandidateOut(BaseModel):
    url: str
    kind: str
    confidence: float
    discovered_by: str
    item_count: int
    sample_items: list[DiscoverySampleOut]
    reason: dict[str, Any]


class DiscoveryPolicyOut(BaseModel):
    mode: Literal["safe", "stealth"]
    reason: dict[str, Any] | None = None


class DiscoveryOut(BaseModel):
    url: str
    final_url: str
    policy: DiscoveryPolicyOut
    candidates: list[DiscoveryCandidateOut]
    probed: int
    robots_refused: bool = False


@router.post("/sources/discover", response_model=DiscoveryOut)
async def post_discover(
    body: DiscoverRequest,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DiscoveryOut:
    """List feed candidates and sample items. Never adds or stores a source."""
    await check_rate(
        session,
        scope="source_discovery",
        subject=str(user.id),
        limit=DISCOVERY_PER_HOUR,
    )
    await session.commit()
    result = await discover_feeds_for_user(session, user_id=user.id, url=body.url)
    response.headers["Cache-Control"] = "private, no-store"
    return DiscoveryOut(**result)
