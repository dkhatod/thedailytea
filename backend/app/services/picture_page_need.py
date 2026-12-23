"""The join point between the page a plan decided and the pictures the paper still owes (ADR-0127).

The plan is the only place that knows what the paper prints, and the first-edition pass ran before
the plan existed: it paid the first eight owed pictures in item order (`decoded_placed` 0 of 12
placed on the 16-source pool, measured 2026-12-17). The scout named the gap (instant-assets-scout
§5): either read a prior edition or compose and then pay what the plan actually prints. This is
the second: `Composed` carries the plan, `printed_addresses` reads every picture the plan prints,
and `pay_page_need` pays **exactly the printed-and-owed set** with the cheap pass once
`ComposeService.compose` has decided and before it writes the edition.

**Semantics — no recompose.** The pass measures into the address-keyed facts store; the edition
this run writes is the plan already decided, byte-identical to the run that paid no page-need pass
(`edition_items`, normalized `page_plan` and `composer_plan` equal). The next compose (or next
open) reads the facts; this one does not change the printed paper — and a second compose inside
one job would be refused by the publication's own `request_key` (the job id): one job prints one
edition (slice C). A refusal (no memory headroom, a dead host) is never the edition's failure.

**Reader-visible owed count.** `printed_owed` counts the distinct pictures this plan prints that
still have no measured facts at the current version; the edition detail route serves it so the
reader can see what the paper still owes.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services import picture_sizes
from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore
from app.services.picture_slice import cheap_passes as cheap_passes
from app.services.picture_slice import measure_owed, owed_rows

logger = logging.getLogger("app.pictures")


def _walk(node: Any, found: list[Mapping[str, Any]]) -> None:
    if isinstance(node, dict):
        picture = node.get("picture")
        if isinstance(picture, dict) and isinstance(picture.get("url"), str):
            found.append(picture)
        if node.get("type") == "picture" and isinstance(node.get("src"), str):
            found.append({"url": node["src"]})
        for value in node.values():
            _walk(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, found)


def printed_pictures(*plans: Any) -> list[Mapping[str, Any]]:
    """Every picture the plans print: composer-plan `picture` dicts, page-plan `picture` prims."""
    found: list[Mapping[str, Any]] = []
    for plan in plans:
        _walk(plan, found)
    return found


def printed_addresses(*plans: Any) -> frozenset[str]:
    """The distinct addresses the plans print, in no particular order."""
    return frozenset(
        picture["url"].strip() for picture in printed_pictures(*plans) if picture["url"].strip()
    )


def owed_from_pictures(
    pictures: Iterable[Mapping[str, Any]], store: PictureFactsStore | None = None
) -> int:
    facts = store or PictureFactsStore.at()
    owed: set[str] = set()
    for picture in pictures:
        address = picture["url"].strip()
        if not address or address in owed:
            continue
        if picture.get("missing") is True or picture.get("unmeasured_reason") == "absent":
            continue
        stored = facts.read(address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            continue
        owed.add(address)
    return len(owed)


def printed_owed(*plans: Any, store: PictureFactsStore | None = None) -> int:
    """How many distinct printed pictures still owe measured facts (the reader-visible count).

    A picture the plan states `missing`/`absent` owes nothing: the frame will never fill, and the
    facts say so. A picture whose facts are in the store at the current version is answered.
    """
    return owed_from_pictures(printed_pictures(*plans), store=store)


async def pay_page_need(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    printed: Iterable[str],
    http: Any = None,
    passes: Any = None,
    limit: int | None = None,
    now: float | None = None,
) -> dict[str, int]:
    """Pay the printed-and-owed set: exactly the plan's printed addresses still in debt.

    A slice is at most the printed set (`limit` may narrow it), with the cheap passes by default:
    this is the reader's path, so it spends no matting model. Never raises for the edition: a
    derived store or a dead host is logged and the stats say what was not measured.
    """
    printed_set = frozenset(address.strip() for address in printed if address and address.strip())
    empty = {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    if not printed_set:
        return empty
    cap = len(printed_set) if limit is None else max(0, min(limit, len(printed_set)))
    try:
        owed = await owed_rows(session, user_id=user_id, limit=cap, only=printed_set, now=now)
        if not owed:
            return empty
        chosen = passes if passes is not None else cheap_passes(len(owed))
        if http is None:
            from app.fetch import build_client

            async with build_client(max_bytes=picture_sizes.MAX_DECODE_BYTES) as client:
                return await measure_owed(
                    owed, picture_sizes._whole_from(client), passes=chosen, now=now
                )
        return await measure_owed(owed, picture_sizes._whole_from(http), passes=chosen, now=now)
    except Exception as exc:  # a derived store or a dead host is not a paper's failure
        logger.warning("page-need pictures: %s", type(exc).__name__)
        return empty


async def pay_page_need_detached(
    session_factory: Any,
    *,
    user_id: uuid.UUID,
    printed: Iterable[str],
    http: Any = None,
    limit: int | None = None,
    now: float | None = None,
) -> dict[str, int]:
    """Read the owed rows in a short session, then fetch/decode with no transaction open."""
    printed_set = frozenset(address.strip() for address in printed if address and address.strip())
    empty = {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    if not printed_set:
        return empty
    cap = len(printed_set) if limit is None else max(0, min(limit, len(printed_set)))
    try:
        async with session_factory() as read_session:
            owed = await owed_rows(
                read_session, user_id=user_id, limit=cap, only=printed_set, now=now
            )
        if not owed:
            return empty
        chosen = cheap_passes(len(owed))
        if http is None:
            from app.fetch import build_client

            async with build_client(max_bytes=picture_sizes.MAX_DECODE_BYTES) as client:
                return await measure_owed(
                    owed, picture_sizes._whole_from(client), passes=chosen, now=now
                )
        return await measure_owed(owed, picture_sizes._whole_from(http), passes=chosen, now=now)
    except Exception as exc:
        logger.warning("page-need pictures: %s", type(exc).__name__)
        return empty


def page_need_hook(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    http: Any = None,
    record: Callable[[str, float, str], None] | None = None,
    session_factory: Any = None,
) -> Callable[[Any], Awaitable[None]]:
    """The `ComposeService.compose(after_plan=…)` hook: pay the plan's printed-and-owed set."""

    async def after_plan(composed: Any) -> None:
        started = time.monotonic()
        plans = [getattr(composed, "composer_plan", None)]
        page_plans = getattr(composed, "page_plans", None)
        if isinstance(page_plans, Mapping):
            plans.extend(page_plans.values())
        printed = printed_addresses(*plans)
        if session_factory is not None:
            stats = await pay_page_need_detached(
                session_factory, user_id=user_id, printed=printed, http=http
            )
        else:
            stats = await pay_page_need(session, user_id=user_id, printed=printed, http=http)
        if record is not None:
            record("page-need", started, "ok")
        if stats.get("measured") or stats.get("failed"):
            logger.info("page-need pictures paid", extra=stats)

    return after_plan


__all__ = [
    "owed_from_pictures",
    "page_need_hook",
    "pay_page_need",
    "pay_page_need_detached",
    "printed_addresses",
    "printed_owed",
    "printed_pictures",
]
