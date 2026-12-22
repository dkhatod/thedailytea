"""One run's picture-header reads: the allowance, the plan, and the sizes they state.

Split out of `picture_sizes.py` when the run's read allowance grew a plan: a source's run may
spend `MAX_READS_PER_RUN` range reads at `MAX_CONCURRENT` at once, in row order, and this module
is where that allowance, the addresses it is pinned to, and the size each answer states live.
`picture_sizes` re-exports these names; the decode half stays there.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

import httpx2 as httpx

from app.core.image_size import HEADER_BYTES, size_of
from app.curated.facts.pictures import MAX_FORM_PROBES, larger_forms

#: How many pictures one item may cost a header read each.
MAX_PICTURES = 4

#: What a header read costs: one range request, not a download.
HEADER_RANGE = f"bytes=0-{HEADER_BYTES - 1}"

#: A fetch that returns the first bytes of a URL, or `None` when it cannot.
type HeaderFetch = Callable[[str], Awaitable[bytes | None]]

#: How many header reads one source's run may spend. A feed of forty items is forty reads
#: without this, and a full refresh of a paper's sources becomes minutes of range requests.
MAX_READS_PER_RUN = 64

#: How many of those may be in flight at once: a picture host is not a job queue. 8 halves the
#: tail (the 4-in-flight fill was 1 060 ms p50; 8 is ~0.5 s projection), and the fetch layer
#: paces each host underneath.
MAX_CONCURRENT = 8


class HeaderBudget:
    """One run's allowance of picture-header reads, with a ceiling and no repeats.

    Three rules, each a test: at most `max_reads` per run, one read per unique url (a feed
    repeats a stock picture across items), and at most `concurrency` in flight. What it
    refuses it counts, so a run can say what it did not read instead of hiding it.
    """

    def __init__(
        self,
        fetch: HeaderFetch,
        *,
        max_reads: int = MAX_READS_PER_RUN,
        concurrency: int = MAX_CONCURRENT,
    ) -> None:
        self._fetch = fetch
        self._max_reads = max(0, max_reads)
        self._slots = asyncio.Semaphore(max(1, concurrency))
        self._seen: set[str] = set()
        self._allowed: set[str] | None = None
        self._next_after: dict[str, list[str]] = {}
        self.reads = 0
        self.deduped = 0
        self.skipped = 0
        self._in_flight = 0
        self.peak = 0

    @property
    def max_reads(self) -> int:
        """How many reads this run may spend on unique addresses."""
        return self._max_reads

    def reserve(self, urls: Sequence[str]) -> None:
        """Pin this run's allowance to these addresses, in this order.

        A batch read together spends its allowance in whatever order the reads answer, so the
        pictures that cross the ceiling would depend on the network. The run plans its rows in
        order first (`fill_changed`) and pins the ceiling to the plan, so a run that wants more
        than its allowance reads the same addresses a sequential pass would have.
        """
        self._allowed = set(urls)
        self._next_after = {}

    def reserve_rows(self, rows: Sequence[Sequence[str]], *, eager: Sequence[str]) -> None:
        """Pin the allowance to the success path, with a failure's freed slot promoted.

        `eager` is the ordered success-path plan (at most `MAX_PICTURES` fills a payload)
        and `rows` each payload's full ordered addresses. When a read answers nothing, the
        next not-yet-allowed address of that payload takes the freed slot — what a
        sequential pass would ask for after a failed picture.
        """
        self._allowed = set(eager)
        self._next_after = {}
        for row in rows:
            for index, url in enumerate(row):
                self._next_after.setdefault(url, list(row[index + 1 :]))

    async def fill(self, payload: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
        """One item's payload, with at most the allowance spent on it."""
        updated, filled = await record_sizes(payload, self._read)
        return updated, filled

    async def _read(self, url: str) -> bytes | None:
        if url in self._seen:
            self.deduped += 1
            return None
        over = self.reads >= self._max_reads or (
            self._allowed is not None and url not in self._allowed
        )
        if over:
            self.skipped += 1
            return None
        self._seen.add(url)
        self.reads += 1
        async with self._slots:
            self._in_flight += 1
            self.peak = max(self.peak, self._in_flight)
            try:
                answer = await self._fetch(url)
            finally:
                self._in_flight -= 1
        if answer is None and self._allowed is not None:
            self._promote(url)
        return answer

    def _promote(self, failed: str) -> None:
        """A failed read frees its fill slot: allow the next address of that payload."""
        allowed = self._allowed
        if allowed is None:
            return
        for candidate in self._next_after.get(failed, ()):
            if candidate not in allowed and candidate not in self._seen:
                allowed.add(candidate)
                return

    def stats(self) -> dict[str, int]:
        """What the run spent, so a log line can say it without saying any url."""
        return {"reads": self.reads, "deduped": self.deduped, "skipped": self.skipped}


def budget_for(http: httpx.AsyncClient) -> HeaderBudget:
    """One run's budget over the run's client: the header fetch is this module's business."""
    return HeaderBudget(_headers_from(http))


def _planned_reads(payload: Mapping[str, Any]) -> list[str]:
    """The addresses one payload would ask for, in the order `record_sizes` asks for them.

    The plan is the **success path** a sequential pass takes: at most `MAX_PICTURES`
    fillable pictures are planned (a picture the facts store already sizes costs no read
    and no form probe; a stated size costs form probes only), and the walk stops once
    `MAX_PICTURES` would have filled. A read that answers nothing frees its fill slot and
    `HeaderBudget._promote` allows the next address of that payload, so a failure keeps
    the same addresses a sequential pass would ask for (`_all_reads` carries the order).
    """
    urls: list[str] = []
    seen: set[str] = set()
    filled = 0

    def plan(picture: Mapping[str, Any]) -> None:
        nonlocal filled
        url = picture.get("url")
        if not isinstance(url, str) or not url.strip():
            return
        if url in seen:
            return  # a repeated url costs no read and fills nothing (the budget dedupes it)
        seen.add(url)
        stored = _stored_size(url)
        if stored is not None:
            filled += 1  # from the store: fills the slot, asks no network
            return
        if not _stated(picture.get("width"), picture.get("height")):
            urls.append(url)
            filled += 1  # success path: a header read fills it
        urls.extend(larger_forms(url)[:MAX_FORM_PROBES])

    image = payload.get("image")
    if isinstance(image, Mapping):
        plan(image)
    extra = payload.get("image_extra_large")
    if isinstance(extra, Mapping) and extra.get("url") and filled < MAX_PICTURES:
        plan(extra)
    body = payload.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        for block in body:
            if (
                isinstance(block, Mapping)
                and block.get("kind") == "image"
                and filled < MAX_PICTURES
            ):
                plan(block)
    return urls


def _all_reads(payload: Mapping[str, Any]) -> list[str]:
    """Every address the payload's slots could ask for, in walk order (no fill cap)."""
    pictures: list[Mapping[str, Any]] = []
    for key in ("image", "image_extra_large"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            pictures.append(value)
    body = payload.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image":
                pictures.append(block)
    urls: list[str] = []
    for picture in pictures:
        url = picture.get("url")
        if not isinstance(url, str) or not url.strip():
            continue
        if _stored_size(url) is not None:
            continue
        if not _stated(picture.get("width"), picture.get("height")):
            urls.append(url)
        urls.extend(larger_forms(url)[:MAX_FORM_PROBES])
    return urls


async def fill_changed(rows: list[dict[str, Any]], budget: HeaderBudget) -> dict[str, int]:
    """Record picture sizes on the rows a run is about to insert, and only those.

    A version that is not being inserted is a version whose payload already states what its
    pictures are, so an unchanged item costs nothing on the next run — which is the whole
    reason this runs after the version diff rather than on every fetched item.

    The rows are read *together*: the budget's `concurrency` is the run's, and a row awaited
    one after another spent one read at a time whatever the budget said. Every row's picture
    dict is own state, so gathering changes no value the payload gets.

    The ceiling is spent in row order: the rows' addresses are planned in order first (what a
    sequential pass would ask for) and the allowance is pinned to that plan, so a run that
    wants more than its allowance reads the same addresses a sequential pass would have.
    """
    eager: list[str] = []
    planned: set[str] = set()
    full_rows: list[list[str]] = []
    for row in rows:
        payload = row.get("payload")
        if not isinstance(payload, dict):
            continue
        for url in _planned_reads(payload):
            if url not in planned:
                planned.add(url)
                eager.append(url)
        full_rows.append(_all_reads(payload))
    budget.reserve_rows(full_rows, eager=eager[: budget.max_reads])

    async def one(row: dict[str, Any]) -> None:
        payload = row.get("payload")
        if isinstance(payload, dict):
            row["payload"], _filled = await budget.fill(payload)

    await asyncio.gather(*(one(row) for row in rows))
    return budget.stats()


def _headers_from(http: httpx.AsyncClient) -> HeaderFetch:
    """A header fetch over the run's client: one byte range, no image, no exception raised."""

    async def fetch(url: str) -> bytes | None:
        try:
            response = await http.get(url, headers={"Range": HEADER_RANGE})
        except (httpx.HTTPError, TimeoutError):
            return None
        return response.content if response.status_code < 400 else None

    return fetch


async def record_sizes(
    payload: Mapping[str, Any], fetch: HeaderFetch, *, limit: int = MAX_PICTURES
) -> tuple[dict[str, Any], int]:
    """The payload with each unsized picture's real size recorded, and how many it filled.

    The payload is copied, so a caller that decides to store nothing has changed nothing.
    """
    filled = 0
    updated = dict(payload)
    image = updated.get("image")
    if isinstance(image, Mapping):
        sized, done = await _sized(dict(image), fetch, allowed=limit - filled)
        # The dict goes back even when no size was filled: a stated size still gains the larger
        # form a probe measured, and a discarded probe is a read the run paid for and threw away.
        updated["image"] = sized
        if done:
            filled += 1

    extra = updated.get("image_extra_large")
    if isinstance(extra, Mapping) and filled < limit:
        sized_extra, done = await _sized(dict(extra), fetch, allowed=limit - filled)
        updated["image_extra_large"] = sized_extra
        if done:
            filled += 1

    body = updated.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        blocks: list[Any] = []
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image" and filled < limit:
                sized, done = await _sized(dict(block), fetch, allowed=1)
                if done:
                    filled += 1
                blocks.append(sized)
                continue
            blocks.append(block)
        updated["body"] = blocks
    return updated, filled


def _stored_size(url: str) -> tuple[int, int] | None:
    """The size this address's stored facts already measured, or None (slice F9).

    A headline-only change appends a version whose payload omits sizes;
    without this, every such ingest re-probes the header and the larger
    forms even though a background pass already decoded the address.
    Only a current-shape record answers — a stale one is re-measured.
    """
    from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore

    try:
        stored = PictureFactsStore.at().read(url)
    except OSError:
        return None
    if stored is None or stored.facts_version != FACTS_VERSION:
        return None
    facts = stored.facts
    width: Any = facts.get("width")
    height: Any = facts.get("height")
    capacity = facts.get("capacity")
    if isinstance(capacity, Mapping):
        width = width if _positive(width) else capacity.get("px_w")
        height = height if _positive(height) else capacity.get("px_h")
    if _positive(width) and _positive(height):
        return (int(width), int(height))
    return None


async def _sized(
    picture: dict[str, Any], fetch: HeaderFetch, *, allowed: int
) -> tuple[dict[str, Any], bool]:
    """One picture's dict, with `width`/`height` if the file states them and none was set.

    Then the same address family's larger forms are asked for, because a source can state a
    320 px still and offer a 1 280 px one at the same video id, or state a 50 px thumbnail while
    its own address asks a CDN for a width. A form is kept only when a range read answered with a
    size larger than the one we hold, so a probe is a measurement and never a guess.
    """
    if allowed <= 0:
        return picture, False
    url = picture.get("url")
    if not isinstance(url, str) or not url.strip():
        return picture, False
    filled = False
    from_store = False
    if not _stated(picture.get("width"), picture.get("height")):
        stored_size = _stored_size(url)
        if stored_size is not None:
            picture["width"], picture["height"] = stored_size
            picture["px_source"] = "decoded"
            filled = True
            from_store = True
        else:
            header = await fetch(url)
            size = size_of(header) if header is not None else None
            if size is not None:
                picture["width"], picture["height"] = size
                picture["px_source"] = "header"
                filled = True
    if not from_store:
        await _larger_forms(picture, fetch)
    return picture, filled


async def _larger_forms(picture: dict[str, Any], fetch: HeaderFetch) -> None:
    """State the largest form of this address that answered, when it beats the current size."""
    forms = larger_forms(picture.get("url") if isinstance(picture.get("url"), str) else None)
    if not forms:
        return
    own = _area((picture.get("width"), picture.get("height")))
    best: tuple[int, str, tuple[int, int]] | None = None
    absent: list[str] = []
    for form in forms[:MAX_FORM_PROBES]:
        header = await fetch(form)
        size = size_of(header) if header is not None else None
        if size is None:
            # A form the host publishes and answers nothing for (404/410, or a read that came
            # back empty). Recorded, not guessed: the facts drop it and the plan states the
            # fallback (`rendition.fallback`, D187). A later measurement rewrites this.
            absent.append(form)
            continue
        area = _area(size)
        if area is None or (own is not None and area <= own):
            continue
        if best is None or area > best[0]:
            best = (area, form, size)
    if best is not None:
        picture["best_form"] = {"url": best[1], "width": best[2][0], "height": best[2][1]}
    if absent:
        picture["forms_absent"] = absent


def _area(size: tuple[Any, Any]) -> int | None:
    """A size's pixel area, when both sides are whole positive numbers."""
    width, height = size
    if not _positive(width) or not _positive(height):
        return None
    return int(width) * int(height)


def _positive(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _stated(width: object, height: object) -> bool:
    """Whether a payload states a usable size: the claim `_state_size` weighs the file against."""
    return (
        isinstance(width, int)
        and isinstance(height, int)
        and not isinstance(width, bool)
        and not isinstance(height, bool)
        and width > 0
        and height > 0
    )
