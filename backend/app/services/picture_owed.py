"""The pictures a paper still owes a measurement, and the pass that pays them (ADR-0127).

A pass measures a bounded slice of the paper's pictures, because a decode is a download and a
model pass is seconds, and a twenty-post feed is more than one pass allows (ADR-0136: the ingest
no longer decodes, so this pass is where a picture gets measured — the worker's background pass
after a scheduled ingest, and a bounded slice before a first edition). Before ADR-0127 the surplus
was stated `skipped` on the item version and never re-read — a version is only measured while it is
being inserted — so a picture's fate was decided by how busy its feed was that night. Measured on
the real paper: 52 of 175 items printed without a picture they had.

Here the surplus is treated as what it is: **work nobody has done yet**. It is derived from the
pool, never stored (a list in the data cannot disagree with the data), and any run may pay a slice
of it. The measurement lands in `PictureFactsStore` against the picture's own address, so the
version that was skipped gains nothing and prints everything.

Why derived rather than a queue table: the pool already states which pictures were measured. A
second row set would need a migration, a scoping rule, a retention rule and a repair path, and it
could still disagree with the payloads — for a fact that is a pure function of public bytes.
"""

from __future__ import annotations

import logging
import uuid

import httpx2 as httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import picture_sizes
from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_passes import DecodePasses
from app.services.picture_slice import (
    OWED_PER_COMPOSE as OWED_PER_COMPOSE,
)
from app.services.picture_slice import (
    OWED_PER_INGEST as OWED_PER_INGEST,
)
from app.services.picture_slice import (
    PICTURE_BATCH as PICTURE_BATCH,
)
from app.services.picture_slice import (
    DecodeFetch,
)
from app.services.picture_slice import (
    Owed as Owed,
)
from app.services.picture_slice import (
    background_passes as background_passes,
)
from app.services.picture_slice import (
    cheap_passes as cheap_passes,
)
from app.services.picture_slice import (
    measure_owed as measure_owed,
)
from app.services.picture_slice import (
    owed_address as owed_address,
)
from app.services.picture_slice import (
    owed_lead as owed_lead,
)
from app.services.picture_slice import (
    owed_rows as owed_rows,
)

logger = logging.getLogger("app.pictures")


async def pay_owed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    fetch: DecodeFetch,
    limit: int = OWED_PER_COMPOSE,
    store: PictureFactsStore | None = None,
    passes: DecodePasses | None = None,
) -> dict[str, int]:
    """Pay a bounded slice of this paper's debt. Never raises for one picture."""
    owed = await owed_rows(session, user_id=user_id, store=store, limit=limit)
    if not owed:
        return {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    return await measure_owed(
        owed, fetch, store=store, passes=passes if passes is not None else DecodePasses()
    )


async def pay_owed_for_paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    http: httpx.AsyncClient | None,
    limit: int = OWED_PER_COMPOSE,
    passes: DecodePasses | None = None,
) -> None:
    """Pay a bounded slice of a paper's unmeasured pictures into the store (ADR-0127, ADR-0136).

    A pass's allowance is smaller than a busy feed, so the debt is derived from the pool and paid
    in slices: the worker's background pass after a scheduled ingest, off the reader's path
    (`OWED_PER_INGEST`), and a bounded slice before a first edition, on the path
    (`OWED_PER_COMPOSE`). `passes` states which model passes the slice may spend: the first
    edition pays the cheap facts only (`cheap_passes`), the background pays the full set. The
    measurement lands in `PictureFactsStore` against the picture's address, so a new picture
    prints everything the next render reads. Never fatal: a paper without its last pictures
    prints.
    """
    if http is None:
        # The tick may hand no client (a scheduled ingest's refresh builds and closes its own):
        # the pass builds one rather than returning before reading a picture (measured
        # 2026-12-17: the pass was handed None and decoded zero pictures in production). Its
        # byte cap is the decode's own ceiling (`MAX_DECODE_BYTES`, 8 MB), not the fetch
        # layer's 5 MB default: a 5-8 MB picture the decode accepts used to hit the transport
        # cap and became a failed slice, retried on every run.
        from app.fetch import build_client

        async with build_client(max_bytes=picture_sizes.MAX_DECODE_BYTES) as client:
            await pay_owed_for_paper(
                session, user_id=user_id, http=client, limit=limit, passes=passes
            )
        return
    try:
        stats = await pay_owed(
            session,
            user_id=user_id,
            fetch=picture_sizes._whole_from(http),
            limit=limit,
            passes=passes if passes is not None else DecodePasses(),
        )
    except Exception as exc:  # a derived store or a dead host is not a paper's failure
        logger.warning("owed pictures: %s", type(exc).__name__)
        return
    if stats["owed"]:
        logger.info("owed pictures paid", extra=stats)


async def pay_first_edition(
    session: AsyncSession, *, user_id: uuid.UUID, http: httpx.AsyncClient | None
) -> None:
    """The reader's first edition: the cheap facts only, one bounded slice (`cheap_passes`)."""
    await pay_owed_for_paper(
        session, user_id=user_id, http=http, passes=cheap_passes(OWED_PER_COMPOSE)
    )


async def pay_background(
    session: AsyncSession, *, user_id: uuid.UUID, http: httpx.AsyncClient | None
) -> None:
    """The scheduled ingest's background pass: the full passes off the reader's path."""
    await pay_owed_for_paper(
        session,
        user_id=user_id,
        http=http,
        limit=OWED_PER_INGEST,
        passes=background_passes(OWED_PER_INGEST),
    )


__all__ = [
    "OWED_PER_COMPOSE",
    "OWED_PER_INGEST",
    "PICTURE_BATCH",
    "Owed",
    "measure_owed",
    "owed_address",
    "owed_lead",
    "owed_rows",
    "pay_background",
    "pay_first_edition",
    "pay_owed",
    "pay_owed_for_paper",
]
