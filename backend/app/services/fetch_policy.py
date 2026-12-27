"""Per-account fetch policy: safe default, explicit warning-acknowledged stealth opt-out.

The account owns the choice; no other account is affected. The API stores the
acknowledgement timestamp and warning version, and every fetch records the
effective mode and a structured reason on its run row.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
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
from app.services.clock import resolve_now

logger = logging.getLogger("app.fetch_policy")


class InvalidFetchPolicyError(AppError):
    code = "invalid_fetch_policy"
    http_status = 422


class FetchPolicyAcknowledgementError(AppError):
    code = "stealth_acknowledgement_required"
    http_status = 422


@dataclass(frozen=True)
class FetchPolicyState:
    mode: FetchMode
    warning_version: str
    warning_text: str
    acknowledged_at: datetime | None
    reason: dict[str, object]
    stealth_available: bool
    stealth_engine: str | None


def _stealth_backend() -> ScraplingBackend:
    return ScraplingBackend()


def state_from_row(row: dict[str, Any]) -> FetchPolicyState:
    mode_raw = row.get("fetch_policy")
    warning = row.get("fetch_policy_warning_version")
    acked = row.get("fetch_policy_acknowledged_at")
    decision = effective_policy(
        mode_raw if isinstance(mode_raw, str) else None,
        warning if isinstance(warning, str) else None,
        acked if isinstance(acked, datetime) else None,
    )
    backend = _stealth_backend()
    available = backend.available
    return FetchPolicyState(
        mode=decision.mode,
        warning_version=WARNING_VERSION,
        warning_text=WARNING_TEXT,
        acknowledged_at=acked if isinstance(acked, datetime) else None,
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
    warning = row.get("fetch_policy_warning_version")
    acked = row.get("fetch_policy_acknowledged_at")
    return effective_policy(
        mode if isinstance(mode, str) else None,
        warning if isinstance(warning, str) else None,
        acked if isinstance(acked, datetime) else None,
    )


async def set_fetch_policy(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    mode: str,
    acknowledge_warning: bool,
    warning_version: str | None,
    now: datetime | None = None,
) -> FetchPolicyState:
    if mode not in (SAFE, STEALTH):
        raise InvalidFetchPolicyError("mode must be safe or stealth")
    if mode == STEALTH:
        if not acknowledge_warning or warning_version != WARNING_VERSION:
            raise FetchPolicyAcknowledgementError(
                "stealth fetch requires the current warning to be acknowledged"
            )
        await AccountRepository(session, user_id=user_id).set_fetch_policy(
            mode=STEALTH,
            warning_version=WARNING_VERSION,
            acknowledged_at=resolve_now(now),
        )
        logger.info(
            "fetch policy changed user=%s mode=stealth warning=%s", user_id, WARNING_VERSION
        )
    else:
        await AccountRepository(session, user_id=user_id).set_fetch_policy(
            mode=SAFE,
            warning_version=None,
            acknowledged_at=None,
        )
        logger.info("fetch policy changed user=%s mode=safe", user_id)
    return await get_fetch_policy(session, user_id=user_id)


def decision_for_source(source: object) -> FetchPolicyDecision:
    """Effective fetch policy for a source row, using its owner's account choice."""
    return effective_policy(
        getattr(source, "fetch_policy", None),
        getattr(source, "fetch_policy_warning_version", None),
        getattr(source, "fetch_policy_acknowledged_at", None),
    )
