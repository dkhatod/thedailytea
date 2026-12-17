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

import asyncio
import logging
import os
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore
from app.services.picture_sizes import Decoded, DecodePasses, measure_body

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

#: How many pictures one slice fetches and measures at once when it spends no matting model.
#: Downloads overlap and the CPU passes run in threads (Pillow and onnxruntime release the GIL);
#: the cap is half the cores at most, so the machine's other work stays alive. A slice that
#: spends the matte runs one picture at a time: a photograph's matte peaks at 13.6 GB resident
#: (measured 2026-12-17, birefnet-portrait) and two in one process is how a run reaches 15 GB.
PICTURE_BATCH = max(1, min(4, (os.cpu_count() or 2) // 2))


@dataclass(frozen=True)
class Owed:
    """One picture the paper can print and has not measured."""

    item_id: uuid.UUID
    address: str
    #: Whether the address is the item's own lead picture (not a body still): only a lead may
    #: spend the matting model (`tools.lead_only`), so the debt states the payload's own shape.
    lead: bool = True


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


def owed_lead(payload: Mapping[str, Any] | None, address: str) -> bool:
    """Whether the owed address is the item's own lead picture, from the payload's own shape."""
    if not isinstance(payload, Mapping):
        return True
    for key in ("image", "image_extra_large"):
        picture = payload.get(key)
        if not isinstance(picture, Mapping):
            continue
        url = picture.get("url")
        form = picture.get("best_form")
        if isinstance(form, Mapping) and isinstance(form.get("url"), str) and form["url"].strip():
            url = form["url"]
        if isinstance(url, str) and url.strip() == address:
            return True
    return False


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
    seen: set[str] = set()
    for row in rows.mappings().all():
        address = owed_address(row["payload"])
        if address is None:
            continue
        if address in seen:
            # A stock picture shared by twelve items is one address and one decode: the debt is
            # per address, so the slice does not spend its allowance on the same file twice.
            continue
        seen.add(address)
        stored = facts.read(address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            continue
        owed.append(
            Owed(item_id=row["item_id"], address=address, lead=owed_lead(row["payload"], address))
        )
        if len(owed) >= max(0, limit):
            break
    return owed


async def measure_owed(
    owed: Iterable[Owed],
    fetch: DecodeFetch,
    *,
    store: PictureFactsStore | None = None,
    passes: DecodePasses | None = None,
    batch: int | None = None,
) -> dict[str, int]:
    """Measure each owed picture once, stating its facts under its address.

    The same decode the ingest runs (`measure_body`), so the store gains everything a payload
    would have carried: capacity, palette, the subject, the enlargement, and the cut-out when the
    run may spend one. A picture already in the store costs one file read and no network, and a
    repeated address in the same slice costs nothing after its first.

    A slice that spends no matting model (`passes.cutouts` false) fetches and measures up to
    `PICTURE_BATCH` pictures at once — the downloads overlap, the CPU passes run in worker threads
    and every picture's facts are its own, so the result does not depend on the batching. A slice
    that may spend the matte stays sequential: one photograph's matte is 13.6 GB resident.
    """
    facts = store or PictureFactsStore.at()
    stats = {"owed": 0, "measured": 0, "known": 0, "failed": 0}
    todo: list[Owed] = []
    seen: set[str] = set()
    for one in owed:
        stats["owed"] += 1
        if one.address in seen:
            stats["known"] += 1
            continue
        seen.add(one.address)
        stored = facts.read(one.address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            stats["known"] += 1
            continue
        todo.append(one)
    parallel = passes is None or not passes.cutouts
    size = max(1, batch if batch is not None else (PICTURE_BATCH if parallel else 1))
    for start in range(0, len(todo), size):
        chunk = todo[start : start + size]
        reads = await asyncio.gather(*(_read(fetch, one.address) for one in chunk))
        if size > 1:
            filled_flags = await asyncio.to_thread(_measure_chunk, chunk, reads, passes)
        else:
            filled_flags = _measure_chunk(chunk, reads, passes)
        for one, filled in zip(chunk, filled_flags, strict=True):
            if filled:
                stats["measured"] += 1
            else:
                stats["failed"] += 1
                logger.info("owed picture not measured item=%s", one.item_id)
    return stats


async def _read(fetch: DecodeFetch, address: str) -> Decoded:
    """One whole-file read; a transport failure is a failed picture, never a failed run."""
    try:
        return await fetch(address)
    except Exception as exc:  # noqa: BLE001 - a dead host must not fail the pass
        logger.info("owed picture fetch failed: %s", type(exc).__name__)
        return Decoded()


def _measure_chunk(
    chunk: list[Owed], reads: list[Decoded], passes: DecodePasses | None
) -> list[bool]:
    """The CPU half of one batch: decode, measure and state each picture from bytes in hand.

    Runs in a worker thread when the slice is batched: Pillow's decode and onnxruntime's sessions
    release the GIL, so the model passes of a batch really overlap.
    """
    filled: list[bool] = []
    for one, read in zip(chunk, reads, strict=True):
        if read.refused or read.skipped or (read.body is None and not read.empty):
            filled.append(False)
            continue
        picture: dict[str, Any] = {"image": {"url": one.address}}
        _payload, done = measure_body(
            picture, read.body or b"", url=one.address, passes=passes, lead=one.lead
        )
        filled.append(done)
    return filled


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
    from app.services.picture_sizes import _whole_from

    if http is None:
        return
    try:
        stats = await pay_owed(
            session,
            user_id=user_id,
            fetch=_whole_from(http),
            limit=limit,
            passes=passes if passes is not None else DecodePasses(),
        )
    except Exception as exc:  # a derived store or a dead host is not a paper's failure
        logger.warning("owed pictures: %s", type(exc).__name__)
        return
    if stats["owed"]:
        logger.info("owed pictures paid", extra=stats)


__all__ = [
    "OWED_PER_COMPOSE",
    "OWED_PER_INGEST",
    "PICTURE_BATCH",
    "Owed",
    "measure_owed",
    "owed_address",
    "owed_lead",
    "owed_rows",
    "pay_owed",
]
