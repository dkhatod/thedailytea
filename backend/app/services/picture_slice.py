"""The bounded slice that pays a paper's picture debt: which passes it buys, and how it batches.

ADR-0136 gives the worker two slices — a first edition on the reader's path (`OWED_PER_COMPOSE`)
and the scheduled ingest's background pass (`OWED_PER_INGEST`). This module owns what each slice
spends (`cheap_passes` / `background_passes`), the debt entry (`Owed`), and the measured pass
(`measure_owed`): one fetch + `measure_body` per address, batched in worker threads when the slice
spends no matting model. `picture_owed` derives the debt and pays it with these.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.picture_budgets import MatteBudget, SubjectBudget
from app.services.picture_decode import measure_body
from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore
from app.services.picture_owed_state import OwedStateStore, facts_params
from app.services.picture_passes import DecodePasses
from app.services.picture_sizes import Decoded

logger = logging.getLogger("app.pictures")

#: How many pictures one first edition may pay for, on the reader's path.
OWED_PER_COMPOSE = 8

#: How many pictures the background pass pays for, off the reader's path.
OWED_PER_INGEST = 16

type DecodeFetch = Callable[[str], Awaitable[Decoded]]

#: How many pictures one slice fetches and measures at once when it spends no matting model.
#: Downloads overlap and each picture's CPU passes run in their own thread (Pillow and
#: onnxruntime release the GIL), measured 1.6x on 8 real pictures with u2netp; the cap is half
#: the cores at most, so the machine's other work stays alive. A slice that spends the matte runs
#: one picture at a time: a photograph's matte peaks at 13.6 GB resident (measured 2026-12-17,
#: birefnet-portrait) and two in one process is how a run reaches 15 GB.
PICTURE_BATCH = max(1, min(4, (os.cpu_count() or 2) // 2))


@dataclass(frozen=True)
class Owed:
    """One picture the paper can print and has not measured."""

    item_id: uuid.UUID
    address: str
    #: Whether the address is the item's own lead picture (not a body still): only a lead may
    #: spend the matting model (`tools.lead_only`), so the debt states the payload's own shape.
    lead: bool = True


def cheap_passes(limit: int = OWED_PER_COMPOSE) -> DecodePasses:
    """The passes a reader's first edition pays: the facts a page needs to print and crop.

    The decode, the measure (with the text detector) and the subject mask — the numbers a page
    reads to place, shape and crop a picture. It spends neither the matting cut-out (a poster
    treatment's clip: 7 s and 13.6 GB a photograph, measured) nor the upscaler (a plate's need):
    measured on the 16-source pool, 28.2 s of 32.8 s of the picture slice for leads the page never
    printed. A picture whose cut-out is not measured states nothing about it, so a pass that
    spends the matting model (`owed_cutouts`) still owes it the answer.

    `subject` reads every picture of the slice it was made for: the slice is already the ceiling,
    so the five-pass cap the eager ingest needed would drop the second half of it.
    """
    return DecodePasses(
        subject=SubjectBudget(max_reads=max(0, limit), max_enlarged=0),
        matte=MatteBudget(max_per_row=0),
        cutouts=False,
        enlarge=False,
    )


def background_passes(limit: int = OWED_PER_INGEST) -> DecodePasses:
    """The passes the background pass pays, off the reader's path: the full set, slice-bounded."""
    return DecodePasses(subject=SubjectBudget(max_reads=max(0, limit)))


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
    state: OwedStateStore | None = None,
    params: Mapping[str, Any] | None = None,
    now: float | None = None,
    only: Collection[str] | None = None,
    respect_clock: bool = True,
) -> list[Owed]:
    """The paper's latest versions whose picture states no facts, **oldest owed first**.

    `DISTINCT ON` reads the version the paper actually prints; a newer version that measured its
    picture wins over an older one that did not, and an archived source states nothing to print.
    An address the store already answers is not owed: the store is the record of what has been
    measured, and a debt list that ignored it would pay the same pictures for ever. The order is
    the debt's own age (`items.created_at`, nulls first, then item id), fair across a pool whose
    item order is insertion order (Linkwarden's `getLinkBatchFairly`: oldest owed first).

    `only` narrows the debt to a set of addresses (the page-need join point: pay exactly the
    pictures the plan prints); `state` is the attempt ledger (`picture_owed_state`): a key that
    is deferred with a clock still in the future or out of attempts is still owed, but not
    attempted again on this slice. `params` is the attempt's idempotency params
    (`facts_params()` by default).
    """
    facts = store or PictureFactsStore.at()
    ledger = state or OwedStateStore.at()
    attempt_params = facts_params() if params is None else dict(params)
    rows = await session.execute(
        text(
            "SELECT item_id, payload FROM ("
            " SELECT DISTINCT ON (iv.item_id) iv.item_id, iv.payload, i.created_at"
            " FROM item_versions iv"
            " JOIN items i ON i.id = iv.item_id"
            " JOIN sources s ON s.id = i.source_id"
            " WHERE i.user_id = :u AND s.archived_at IS NULL"
            " ORDER BY iv.item_id, iv.revision DESC"
            ") latest ORDER BY latest.created_at ASC NULLS FIRST, latest.item_id ASC"
        ),
        {"u": user_id},
    )
    owed: list[Owed] = []
    seen: set[str] = set()
    for row in rows.mappings().all():
        address = owed_address(row["payload"])
        if address is None:
            continue
        if only is not None and address not in only:
            continue
        if address in seen:
            # A stock picture shared by twelve items is one address and one decode: the debt is
            # per address, so the slice does not spend its allowance on the same file twice.
            continue
        seen.add(address)
        stored = facts.read(address)
        if stored is not None and stored.facts_version == FACTS_VERSION:
            continue
        record = ledger.read(address, attempt_params)
        if respect_clock and record is not None and not record.may_attempt(now):
            continue
        owed.append(
            Owed(item_id=row["item_id"], address=address, lead=owed_lead(row["payload"], address))
        )
        if len(owed) >= max(0, limit):
            break
    return owed


async def count_owed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    store: PictureFactsStore | None = None,
) -> int:
    """How many distinct pictures this paper still owes a measurement, whatever their clock.

    The reader-visible count: deferred and failed-but-owed keys count (they are still owed);
    only a measured address or a stated absence leaves the debt. One query, no limit.
    """
    return len(
        await owed_rows(session, user_id=user_id, store=store, limit=1 << 30, respect_clock=False)
    )


async def measure_owed(
    owed: Iterable[Owed],
    fetch: DecodeFetch,
    *,
    store: PictureFactsStore | None = None,
    passes: DecodePasses | None = None,
    batch: int | None = None,
    state: OwedStateStore | None = None,
    params: Mapping[str, Any] | None = None,
    now: float | None = None,
) -> dict[str, int]:
    """Measure each owed picture once, stating its facts under its address.

    The same decode the ingest runs (`measure_body`), so the store gains everything a payload
    would have carried: capacity, palette, the subject, the enlargement, and the cut-out when the
    run may spend one. A picture already in the store costs one file read and no network, and a
    repeated address in the same slice costs nothing after its first.

    A slice that spends no matting model (`passes.cutouts` false) fetches up to `PICTURE_BATCH`
    pictures at once and measures **each picture in its own thread** (`asyncio.gather` of
    per-picture `to_thread`): the CPU passes of one batch really overlap, measured 1.6x on 8
    real pictures with u2netp, and every picture's facts are its own, so the result does not
    depend on the batching. A slice that may spend the matte stays one picture at a time: one
    photograph's matte is 13.6 GB resident.

    Each outcome lands in the attempt ledger (`picture_owed_state`): a measured picture is
    `success`, a failed one `failure` with its reason and one more attempt. The key is the
    address plus `params` (`facts_params()` by default), so the same measurement is never
    repeated for the same version.
    """
    facts = store or PictureFactsStore.at()
    ledger = state or OwedStateStore.at()
    attempt_params = facts_params() if params is None else dict(params)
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
            outcomes = await asyncio.gather(
                *(
                    asyncio.to_thread(_measure_one, one, read, passes)
                    for one, read in zip(chunk, reads, strict=True)
                )
            )
        else:
            outcomes = [
                _measure_one(one, read, passes) for one, read in zip(chunk, reads, strict=True)
            ]
        for one, (filled, why) in zip(chunk, outcomes, strict=True):
            moment = time.time() if now is None else float(now)
            if filled:
                stats["measured"] += 1
                ledger.record_success(one.address, attempt_params, now=moment)
            else:
                stats["failed"] += 1
                ledger.record_failure(
                    one.address,
                    attempt_params,
                    why or {"kind": "picture", "code": "failed", "params": {}},
                    now=moment,
                )
                logger.info("owed picture not measured item=%s", one.item_id)
    return stats


async def _read(fetch: DecodeFetch, address: str) -> Decoded:
    """One whole-file read; a transport failure is a failed picture, never a failed run."""
    try:
        return await fetch(address)
    except Exception as exc:
        logger.info("owed picture fetch failed: %s", type(exc).__name__)
        return Decoded()


def _measure_one(
    one: Owed, read: Decoded, passes: DecodePasses | None
) -> tuple[bool, dict[str, Any] | None]:
    """One picture's CPU half: decode, measure and state it from bytes already in hand.

    Runs in the picture's own worker thread when the slice is batched: Pillow's decode and
    onnxruntime's sessions release the GIL, so the passes of one batch really overlap. When the
    read failed, the answer is the reason, not a fact.
    """
    if read.refused:
        return False, {"kind": "picture", "code": "refused", "params": {}}
    if read.skipped:
        return False, {"kind": "picture", "code": "skipped", "params": {}}
    if read.body is None and not read.empty:
        return False, {"kind": "picture", "code": "transport", "params": {}}
    if read.empty:
        return False, {"kind": "picture", "code": "absent", "params": {}}
    picture: dict[str, Any] = {"image": {"url": one.address}}
    _payload, done = measure_body(
        picture, read.body or b"", url=one.address, passes=passes, lead=one.lead
    )
    if not done:
        return False, {"kind": "picture", "code": "absent", "params": {}}
    return True, None
