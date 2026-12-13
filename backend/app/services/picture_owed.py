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
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore
from app.services.picture_sizes import Decoded, DecodePasses, record_quality

logger = logging.getLogger("app.pictures")

#: How many pictures a first edition may pay for, on the reader's path. Two model passes and a
#: decode each, eight at a time: small enough that a reader waits a few seconds, large enough to
#: end a backlog in days. A repeat compose pays nothing — the store is warm from the background.
OWED_PER_COMPOSE = 8

#: How many pictures the background pass pays for, off the reader's path. A scheduled ingest
#: feeds new versions into the debt; a pass measures a slice here, where no reader is waiting, so
#: it runs the full passes the first edition cannot afford to block on. A large backlog drains
#: over passes (a lead before each scheduled compose), not in one.
OWED_PER_INGEST = 16

type DecodeFetch = Callable[[str], Awaitable[Decoded]]


@dataclass(frozen=True)
class Owed:
    """One picture the paper can print and has not measured."""

    item_id: uuid.UUID
    address: str


def owed_address(payload: Mapping[str, Any] | None) -> str | None:
    """The address this payload owes a measurement for, or `None` when it owes nothing.

    One rule, and it is the payload's own words: a picture with an address, no measured facts,
    and not stated absent (`missing`, or a file a run refused at the byte ceiling). An item with
    no picture owes nothing, and a measured item owes nothing however it was measured.
    """
    if not isinstance(payload, Mapping):
        return None
    image = payload.get("image")
    if not isinstance(image, Mapping):
        return None
    if isinstance(image.get("picture_facts"), Mapping):
        return None
    if image.get("missing") is True:
        return None
    if image.get("unmeasured_reason") == "absent":
        return None
    # `refused` is owed again: the run would not spend the bytes, which is a decision about cost,
    # not a fact about the file, and the next run may hold a different budget.
    address = image.get("url")
    if not isinstance(address, str) or not address.strip():
        return None
    form = image.get("best_form")
    larger = form.get("url") if isinstance(form, Mapping) else None
    if isinstance(larger, str) and larger.strip():
        # A probed form is the address the page prints (`facts.pictures._best_form`), so it is
        # the one a measurement is owed for: the thumbnail's facts would not describe it.
        address = larger
    return address.strip()


async def owed_rows(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    store: PictureFactsStore | None = None,
    limit: int = OWED_PER_COMPOSE,
) -> list[Owed]:
    """The paper's latest versions whose picture states no facts, cheapest first.

    `DISTINCT ON` reads the version the paper actually prints; a newer version that measured its
    picture wins over an older one that did not, and an archived source states nothing to print.
    An address the store already answers is not owed: the store is the record of what has been
    measured, and a debt list that ignored it would pay the same pictures for ever.
    """
    facts = store or PictureFactsStore.at()
    rows = await session.execute(
        text(
            "SELECT DISTINCT ON (iv.item_id) iv.item_id, iv.payload"
            " FROM item_versions iv"
            " JOIN items i ON i.id = iv.item_id"
            " JOIN sources s ON s.id = i.source_id"
            " WHERE i.user_id = :u AND s.archived_at IS NULL"
            " ORDER BY iv.item_id, iv.revision DESC"
        ),
        {"u": user_id},
    )
    owed: list[Owed] = []
    for row in rows.mappings().all():
        address = owed_address(row["payload"])
        if address is None:
            continue
        stored = facts.read(address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            continue
        owed.append(Owed(item_id=row["item_id"], address=address))
        if len(owed) >= max(0, limit):
            break
    return owed


async def measure_owed(
    owed: Iterable[Owed],
    fetch: DecodeFetch,
    *,
    store: PictureFactsStore | None = None,
    passes: DecodePasses | None = None,
) -> dict[str, int]:
    """Measure each owed picture once, stating its facts under its address.

    The same decode the ingest runs (`record_quality`), so the store gains everything a payload
    would have carried: capacity, palette, the subject, the enlargement, and the cut-out when the
    run may spend one. A picture already in the store costs one file read and no network.
    """
    facts = store or PictureFactsStore.at()
    stats = {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    for one in owed:
        stats["owed"] += 1
        stored = facts.read(one.address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            stats["known"] += 1
            continue
        payload, filled = await record_quality(
            {"image": {"url": one.address}}, fetch, limit=1, passes=passes
        )
        if filled:
            stats["measured"] += 1
        else:
            stats["failed"] += 1
            logger.info("owed picture not measured item=%s", one.item_id)
        del payload
    return stats


async def pay_owed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    fetch: DecodeFetch,
    limit: int = OWED_PER_COMPOSE,
    store: PictureFactsStore | None = None,
) -> dict[str, int]:
    """Pay a bounded slice of this paper's debt. Never raises for one picture."""
    owed = await owed_rows(session, user_id=user_id, store=store, limit=limit)
    if not owed:
        return {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    return await measure_owed(owed, fetch, store=store, passes=DecodePasses())


__all__ = [
    "OWED_PER_COMPOSE",
    "OWED_PER_INGEST",
    "Owed",
    "measure_owed",
    "owed_address",
    "owed_rows",
    "pay_owed",
]


async def pay_owed_for_paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    http: httpx.AsyncClient | None,
    limit: int = OWED_PER_COMPOSE,
) -> None:
    """Pay a bounded slice of a paper's unmeasured pictures into the store (ADR-0127, ADR-0136).

    A pass's allowance is smaller than a busy feed, so the debt is derived from the pool and paid
    in slices: the worker's background pass after a scheduled ingest, off the reader's path
    (`OWED_PER_INGEST`), and a bounded slice before a first edition, on the path
    (`OWED_PER_COMPOSE`). The measurement lands in `PictureFactsStore` against the picture's
    address, so a new picture prints everything the next render reads. Never fatal: a paper
    without its last pictures prints.
    """
    from app.services.picture_sizes import _whole_from

    if http is None:
        return
    try:
        stats = await pay_owed(session, user_id=user_id, fetch=_whole_from(http), limit=limit)
    except Exception as exc:  # a derived store or a dead host is not a paper's failure
        logger.warning("owed pictures: %s", type(exc).__name__)
        return
    if stats["owed"]:
        logger.info("owed pictures paid", extra=stats)
