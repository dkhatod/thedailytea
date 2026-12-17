"""Recording a picture's real pixel size in the payload it came in.

Most sources state a picture without a size: a feed gives a URL, nothing more, and the
composer then had to guess the shape and fell back to 3:2. The picture does state its
size — in its own header — so ingest asks for the first 64 kB of each unsized picture and
records what the file says, in the payload fields the facts already read
(`image.width`/`image.height`, and the same two keys on a body image block).

Rules, and each one is a test:

- **The bytes are the truth about a size; a claim they contradict is corrected and the
  correction is recorded.** A picture's size is claimed twice: the payload may state it, and
  the address may carry a CDN token (`…-500x500.jpg`) the facts read as a fallback. One 56x56
  file was claimed 500x500, and the page drew a frame 64 times the pixels it has. A header
  read (`record_sizes`) fills a missing size and never overwrites one; a decode
  (`record_quality`) states the file's own size and records the claim it overruled as
  `size_corrected` (`{kind, code, params}`), so a reader of the payload sees both.
- **A few pictures per item, not a download per picture.** `MAX_PICTURES` bounds the work
  one item can cause, and each fetch asks for a byte range: 64 kB, never the file.
- **Best effort, and silent only about its own failure.** A picture that cannot be read
  keeps the payload it had, and the run records how many it filled rather than failing a
  whole source over one broken image. Nothing here logs a URL: a URL is content.
- **The ingest records a size; the worker pays for the decode (ADR-0136).** The ingest asks
  the header for a size and writes the version; it no longer decodes. The decode — the whole
  file, the `whole` numbers, the subject, the cut-out — is the worker's background and
  first-edition pass, which measures what a paper still owes (ADR-0127): a picture is either
  measured or owed, and a version is never measured twice. `MEASURED_KEYS` is the gate: a
  payload missing any of the numbers is owed, not `skipped` for good.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

import httpx

from app.core.image_size import HEADER_BYTES, size_of
from app.core.picture_quality import Quality, measure
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    PictureFacts,
    PicturePalette,
    facts_for,
)
from app.curated.facts.pictures import MAX_FORM_PROBES, larger_forms, size_in_url
from app.services.picture_passes import (  # noqa: F401 - the budgets are re-exported
    MAX_ENLARGED_PER_RUN,
    MAX_SUBJECTS_PER_RUN,
    DecodePasses,
    MatteBudget,
    SubjectBudget,
    _state_cutout,
    _state_enlargement,
    _state_subject,
)

#: How many pictures one item may cost a header read each.
MAX_PICTURES = 4

logger = logging.getLogger("app.pictures")

#: What a header read costs: one range request, not a download.
HEADER_RANGE = f"bytes=0-{HEADER_BYTES - 1}"

#: A fetch that returns the first bytes of a URL, or `None` when it cannot.
type HeaderFetch = Callable[[str], Awaitable[bytes | None]]

#: How many header reads one source's run may spend. A feed of forty items is forty reads
#: without this, and a full refresh of a paper's sources becomes minutes of range requests.
MAX_READS_PER_RUN = 64

#: How many of those may be in flight at once: a picture host is not a job queue.
MAX_CONCURRENT = 4

#: The largest file a decode will spend bytes on. A picture past this states its header size
#: and no sharpness, and the facts record `unmeasured_reason: refused` rather than `missing`.
#: 8 MB, not 3: the real leads this ceiling used to skip are 3.7-12 MB (measured: one theverge
#: lead on heavy-14 is 4 457 951 bytes), and a refused lead is 204 items that read as broken.
MAX_DECODE_BYTES = 8 * 1024 * 1024

#: Every number a decode states, as the payload spells them. A picture missing any of them is
#: decoded again: the set grew when the `whole` trio landed (ADR-0094 amendment 03), and a
#: payload that states some of the numbers is one the page cannot ask the `whole` question of.
MEASURED_KEYS = (
    "sharpness",
    "contrast",
    "focus_x",
    "focus_y",
    "ink",
    "flat",
    "edge",
    "palette",
    "picture_facts",
)


@dataclass(frozen=True)
class Decoded:
    """What one whole-file read came to: its bytes, or why there are none.

    There are four ways to hold no bytes, and the payload must tell them apart, because only
    one of them is a fact about the file:

    - **`refused`** — the run would not read it: past the byte ceiling (six real leads on live
      2026-11-16 are 3.7-12 MB). A budget is not a fact, so nothing is stated but the reason.
    - **`skipped`** — the address was not read at all: the run's allowance was spent, or the
      same URL was already read. Also a budget, and a different one to report.
    - **`empty`** — the address answered and holds no picture (an error status). The frame
      will never fill, so the facts state `missing`.
    - **neither** — a transport failure, which says nothing about the file at all.
    """

    body: bytes | None = None
    refused: bool = False
    empty: bool = False
    #: The address was not read at all this run: an allowance spent, or a URL already read.
    #: A budget is not a fact about the file, and it is not the same `refused` as a ceiling.
    skipped: bool = False


#: A fetch that reads a whole file for its measurements, or says why it did not.
type DecodeFetch = Callable[[str], Awaitable[Decoded]]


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

    async def fill(self, payload: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
        """One item's payload, with at most the allowance spent on it."""
        updated, filled = await record_sizes(payload, self._read)
        return updated, filled

    async def _read(self, url: str) -> bytes | None:
        if url in self._seen:
            self.deduped += 1
            return None
        over = (
            url not in self._allowed if self._allowed is not None else self.reads >= self._max_reads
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
                return await self._fetch(url)
            finally:
                self._in_flight -= 1

    def stats(self) -> dict[str, int]:
        """What the run spent, so a log line can say it without saying any url."""
        return {"reads": self.reads, "deduped": self.deduped, "skipped": self.skipped}


def budget_for(http: httpx.AsyncClient) -> HeaderBudget:
    """One run's budget over the run's client: the header fetch is this module's business."""
    return HeaderBudget(_headers_from(http))


def _planned_reads(payload: Mapping[str, Any]) -> list[str]:
    """The addresses one payload would ask for, in the order `record_sizes` asks for them.

    Every picture in the payload, not only the first `MAX_PICTURES` that fill: a read that
    states no size does not count against that ceiling, and a sequential pass goes on to the
    next picture, so the plan lists every address the run could ask for. An address whose
    size the facts store already states costs no read and no form probe.
    """
    pictures: list[Mapping[str, Any]] = []
    image = payload.get("image")
    if isinstance(image, Mapping):
        pictures.append(image)
    extra = payload.get("image_extra_large")
    if isinstance(extra, Mapping) and extra.get("url"):
        pictures.append(extra)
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
    plan: list[str] = []
    planned: set[str] = set()
    for row in rows:
        payload = row.get("payload")
        if not isinstance(payload, dict):
            continue
        for url in _planned_reads(payload):
            if url not in planned:
                planned.add(url)
                plan.append(url)
    budget.reserve(plan[: budget.max_reads])

    async def one(row: dict[str, Any]) -> None:
        payload = row.get("payload")
        if isinstance(payload, dict):
            row["payload"], _filled = await budget.fill(payload)

    await asyncio.gather(*(one(row) for row in rows))
    return budget.stats()


async def record_quality(
    payload: Mapping[str, Any],
    fetch: DecodeFetch,
    *,
    limit: int = MAX_PICTURES,
    passes: DecodePasses | None = None,
) -> tuple[dict[str, Any], int]:
    """The payload with each picture measured from its own pixels, and how many it filled.

    A picture the payload already states every number for is left alone. The decode states the
    file's own size, so a size the bytes contradict is corrected: the payload keeps the truth
    and records the claim it overruled in `size_corrected`.
    """
    filled = 0
    updated = dict(payload)
    image = updated.get("image")
    if isinstance(image, Mapping):
        measured, done = await _measured(
            dict(image), fetch, allowed=limit, passes=passes, lead=True
        )
        # The dict goes back even when nothing was measured: a picture the address cannot
        # paint states `missing`, and this is the only path that carries that fact.
        updated["image"] = measured
        if done:
            filled += 1

    # The release page prints the show's extraLarge cover, not its card thumbnail. It
    # must be measured by the same desk or the hero cannot claim an honest size.
    extra = updated.get("image_extra_large")
    if isinstance(extra, Mapping) and filled < limit:
        measured_extra, done = await _measured(
            dict(extra), fetch, allowed=limit - filled, passes=passes, lead=True
        )
        updated["image_extra_large"] = measured_extra
        if done:
            filled += 1

    body = updated.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        blocks: list[Any] = []
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image" and filled < limit:
                measured, done = await _measured(
                    dict(block), fetch, allowed=1, passes=passes, lead=False
                )
                if done:
                    filled += 1
                blocks.append(measured)
                continue
            blocks.append(block)
        updated["body"] = blocks
    # A watch form paints each band from that show's own art, so its cover and banner need
    # the same measured palette as a story's lead. No extra network read: `_measured` reads
    # a picture only while its own facts are absent.
    entries = updated.get("next")
    if isinstance(entries, Sequence) and not isinstance(entries, str):
        rows: list[Any] = []
        for row in entries:
            if not isinstance(row, Mapping):
                rows.append(row)
                continue
            measured_row = dict(row)
            for key in ("image", "banner"):
                picture = measured_row.get(key)
                if isinstance(picture, Mapping) and filled < limit:
                    measured, done = await _measured(dict(picture), fetch, allowed=1, passes=passes)
                    if done:
                        filled += 1
                    measured_row[key] = measured
            rows.append(measured_row)
        updated["next"] = rows
    return updated, filled


async def _measured(
    picture: dict[str, Any],
    fetch: DecodeFetch,
    *,
    allowed: int,
    passes: DecodePasses | None = None,
    lead: bool = True,
) -> tuple[dict[str, Any], bool]:
    """One picture's dict, with what its pixels state, if it is not measured already.

    `lead` is the payload's own shape: the item's `image` (and its larger form) is a lead, a body
    block is not, so a cut-out's budget is spent where a page could print the result.
    """
    measured = all(picture.get(number) is not None for number in MEASURED_KEYS)
    owed = passes.owes_cutout(picture, lead=lead) if passes is not None else False
    if allowed <= 0 or (measured and not owed):
        return picture, False
    url = picture.get("url")
    if not isinstance(url, str) or not url.strip():
        return picture, False
    # Measure the address the page will print, not the thumbnail it came from: a probe that
    # found a larger form states it here, and one decode then describes the file we hold.
    form = picture.get("best_form")
    form_url: str | None = None
    if isinstance(form, dict) and isinstance(form.get("url"), str) and form["url"].strip():
        form_url = form["url"]
        url = form_url
    read = await fetch(url)
    if read.refused or read.skipped:
        # The run would not spend the read (the byte ceiling, the allowance, an address it
        # already read): a budget is not a fact about the file, so the picture keeps its place
        # and states only why it holds no number. The page can print the difference.
        picture["unmeasured_reason"] = "refused" if read.refused else "skipped"
        return picture, False
    if read.body is None and not read.empty:
        # A transport failure says nothing about the picture: a transient timeout must not
        # drop a photograph from the paper.
        return picture, False
    quality = measure(read.body) if read.body else None
    if quality is None:
        # The address answered and holds no readable picture: no bytes, a page where an image
        # should be, or a file Pillow refuses. That is a fact the page must have: a frame that
        # will never fill is worse than the space it takes.
        picture["missing"] = True
        picture["unmeasured_reason"] = "absent"
        return picture, False
    if form_url is not None:
        # The probe's form is the file we measured, so it is the address we hold from here on:
        # the payload states one address and one set of measurements, and they are about each
        # other. This comes BEFORE the passes below because they record the address they read
        # (`_state_cutout` names the plate's source): a plate named against the thumbnail would
        # name a picture the item does not state, and the serving route is then a 404.
        picture["url"] = form_url
        picture.pop("best_form", None)
    picture["sharpness"] = round(quality.sharpness, 3)
    picture["contrast"] = round(quality.contrast, 3)
    picture["focus_x"] = round(quality.focus_x, 3)
    picture["focus_y"] = round(quality.focus_y, 3)
    picture["ink"] = round(quality.ink, 3)
    picture["flat"] = round(quality.flat, 3)
    picture["edge"] = round(quality.edge, 3)
    if quality.colour is not None:
        picture["colour"] = quality.colour
    picture["palette"] = quality.palette
    picture["picture_facts"] = facts_payload(quality, url=url).model_dump(mode="json")
    _remember_facts(picture["picture_facts"], url, read.body or b"")
    _state_subject(picture, read.body or b"", passes.subject if passes is not None else None)
    _state_cutout(picture, read.body or b"", passes, lead=lead)
    _state_enlargement(
        picture,
        read.body or b"",
        passes.subject if passes is not None else None,
        width=quality.px_w,
        height=quality.px_h,
    )
    _state_size(picture, quality, url)
    return picture, True


def _remember_facts(facts: dict[str, Any], url: str | None, body: bytes) -> None:
    """Record this address's facts so a row that never measured them can still print (§ADR-0127).

    A derived store is disposable: a disk that refuses the write costs a re-measure, never the
    run, so this never raises. The digest states which bytes the facts are about, so a file that
    changed at the same address is recognisable as stale instead of silently wrong.
    """
    from app.services.picture_facts_store import PictureFactsStore

    if not url:
        return
    try:
        PictureFactsStore.at().write(
            url, facts, content_digest=hashlib.sha256(body).hexdigest() if body else None
        )
    except OSError as error:  # a full or read-only disk is not a picture's problem
        logger.warning("picture facts not stored: %s", type(error).__name__)


def facts_payload(quality: Quality, *, url: str | None = None) -> PictureFacts:
    """One contract record from one decode; the only mapping from the picture desk.

    The four printed palette tones keep their bytes; OKLCH clusters, the quiet map and the
    value weight are new measured facts from that same quantised copy. Nothing here chooses
    a treatment or a refusal beyond what the pixels state.
    """
    capacity = PictureCapacity(
        px_w=quality.px_w,
        px_h=quality.px_h,
        focus=(quality.focus_x, quality.focus_y),
        sharpness=quality.sharpness,
        contrast=quality.contrast,
        ink=quality.ink,
        flat=quality.flat,
        edge=quality.edge,
        value_weight=quality.value_weight,
        quiet_cells=quality.quiet_cells,
        quiet_region=quality.quiet_region,
        animated=quality.animated,
        px_source="decoded",
        frame=quality.frame,
        bars=cast(Any, quality.bars),
        caption=quality.caption,
        caption_top=quality.caption_top,
        baked_text=quality.baked_text,
    )
    palette = PicturePalette.model_validate(
        {
            **quality.palette,
            "key_hue": quality.key_hue,
            "darkest_saturated": quality.darkest_saturated,
            "clusters": quality.clusters,
        }
    )
    return facts_for(
        url=url,
        capacity=capacity,
        palette=palette,
        colour=quality.colour,
        measured=True,
        content_hash=quality.content_hash,
    )


def _state_size(picture: dict[str, Any], quality: Quality, url: str) -> None:
    """The file's own size on the payload, and the claim it overruled, when it overruled one.

    A picture's size can be claimed twice, and the file outranks both. The payload may state
    it, and the address may carry it as a CDN token (`…-500x500.jpg`), which the facts read as
    a fallback when the payload states nothing (`facts.pictures.sized`). One 56x56 picture was
    claimed 500x500 and the page drew a frame 64 times the pixels it has, so when the decode
    overrules a claim it records it — structured, so the page (or the critic) can print the
    claim rather than take it on trust.
    """
    claim = "stated"
    stated = (picture.get("width"), picture.get("height"))
    if not _stated(*stated):
        claim = "address"
        token = size_in_url(url)
        stated = token if token is not None else (None, None)
    if _stated(*stated) and stated != (quality.px_w, quality.px_h):
        picture["size_corrected"] = {
            "kind": "signal",
            "code": "picture.size_corrected",
            "params": {
                "claim": claim,
                "stated_w": stated[0],
                "stated_h": stated[1],
                "px_w": quality.px_w,
                "px_h": quality.px_h,
            },
        }
    picture["width"], picture["height"] = quality.px_w, quality.px_h
    picture["px_source"] = "decoded"


def _whole_from(http: httpx.AsyncClient) -> DecodeFetch:
    """A whole-file fetch over the run's client, for a decode. Failure is empty, never a raise.

    The body is read in chunks and abandoned past `MAX_DECODE_BYTES`, so a 12 MB original
    costs the first 8 MB and then answers `refused` instead of filling the run's memory —
    or, worse, growing a `missing` fact out of a cost decision.
    """

    async def fetch(url: str) -> Decoded:
        try:
            async with http.stream("GET", url, headers={"Accept": "image/*"}) as response:
                if response.status_code >= 400:
                    return Decoded(empty=True)
                stated = response.headers.get("content-length", "")
                if stated.isdigit() and int(stated) > MAX_DECODE_BYTES:
                    return Decoded(refused=True)
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks += chunk
                    if len(chunks) > MAX_DECODE_BYTES:
                        return Decoded(refused=True)
                return Decoded(body=bytes(chunks))
        except (httpx.HTTPError, TimeoutError):
            return Decoded()

    return fetch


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
