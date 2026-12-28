"""Per-account fetch policy: stealth default, explicit safe opt-out.

The account owns the choice; no other account is affected. Stealth is the
default for every account and source, including Cloudflare-solving stealth
renders; choosing `safe` explicitly disables stealth, browser render and
Cloudflare solving and obeys robots.txt. Every fetch records the effective mode
and a structured reason on its run row.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.fetch.policy import (
    SAFE,
    STEALTH,
    WARNING_TEXT,
    WARNING_VERSION,
    FetchMode,
    FetchPolicyDecision,
    effective_policy,
)
from app.fetch.stealth import ScraplingBackend
from app.repositories.account import AccountRepository

logger = logging.getLogger("app.fetch_policy")


class InvalidFetchPolicyError(AppError):
    code = "invalid_fetch_policy"
    http_status = 422


@dataclass(frozen=True)
class FetchPolicyState:
    mode: FetchMode
    warning_version: str
    warning_text: str
    reason: dict[str, object]
    stealth_available: bool
    stealth_engine: str | None


def _stealth_backend() -> ScraplingBackend:
    return ScraplingBackend()


def state_from_row(row: dict[str, Any]) -> FetchPolicyState:
    mode_raw = row.get("fetch_policy")
    decision = effective_policy(mode_raw if isinstance(mode_raw, str) else None)
    backend = _stealth_backend()
    available = backend.available
    return FetchPolicyState(
        mode=decision.mode,
        warning_version=WARNING_VERSION,
        warning_text=WARNING_TEXT,
        reason=decision.reason,
        stealth_available=available,
        stealth_engine=backend.name if available else None,
    )


async def get_fetch_policy(session: AsyncSession, *, user_id: uuid.UUID) -> FetchPolicyState:
    row = await AccountRepository(session, user_id=user_id).get_fetch_policy()
    return state_from_row(row)


async def resolve_effective_policy(
    session: AsyncSession, *, user_id: uuid.UUID
) -> FetchPolicyDecision:
    row = await AccountRepository(session, user_id=user_id).get_fetch_policy()
    mode = row.get("fetch_policy")
    return effective_policy(mode if isinstance(mode, str) else None)


async def set_fetch_policy(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    mode: str,
) -> FetchPolicyState:
    if mode not in (SAFE, STEALTH):
        raise InvalidFetchPolicyError("mode must be safe or stealth")
    await AccountRepository(session, user_id=user_id).set_fetch_policy(mode=mode)
    logger.info("fetch policy changed user=%s mode=%s", user_id, mode)
    return await get_fetch_policy(session, user_id=user_id)


def decision_for_source(source: object) -> FetchPolicyDecision:
    """Effective fetch policy for a source row, using its owner's account choice."""
    mode = getattr(source, "fetch_policy", None)
    return effective_policy(mode if isinstance(mode, str) else None)
