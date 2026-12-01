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
- **One decode per picture, and the field set is the gate.** A payload measured before the
  `whole` numbers existed states four of the seven numbers, so the page cannot ask the
  `whole` question of it; it is decoded again (`MEASURED_KEYS`). A version stored before
  ADR-0094 amendment 03 therefore gains the numbers the next time its item changes, and an
  unchanged one is not re-measured — the same re-run rule amendment 01 states.
"""

from __future__ import annotations

import asyncio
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

#: How many pictures one item may cost a header read each.
MAX_PICTURES = 4

#: What a header read costs: one range request, not a download.
HEADER_RANGE = f"bytes=0-{HEADER_BYTES - 1}"

#: A fetch that returns the first bytes of a URL, or `None` when it cannot.
type HeaderFetch = Callable[[str], Awaitable[bytes | None]]

#: How many header reads one source's run may spend. A feed of forty items is forty reads
#: without this, and a full refresh of a paper's sources becomes minutes of range requests.
MAX_READS_PER_RUN = 64

#: How many of those may be in flight at once: a picture host is not a job queue.
MAX_CONCURRENT = 4

#: How many pictures one run may **decode** (a whole file, not a header). A decode is how a
#: picture states its true size, its sharpness, its contrast, its colour and where its
#: subject is (`core.picture_quality`), and it costs a download instead of a range request:
#: bounded harder than the header reads, and never repeated for one address.
MAX_QUALITY_PER_RUN = 24

#: How many pictures one run may cost a subject pass. The model is 100 ms a picture on this machine,
#: so the ceiling is a small fixed slice of a run, not a share of it. A picture past it states no
#: subject: the slot is nullable, and a poster falls back to its maskless layout.
MAX_SUBJECTS_PER_RUN = 8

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
        self.reads = 0
        self.deduped = 0
        self.skipped = 0
        self._in_flight = 0
        self.peak = 0

    async def fill(self, payload: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
        """One item's payload, with at most the allowance spent on it."""
        updated, filled = await record_sizes(payload, self._read)
        return updated, filled

    async def _read(self, url: str) -> bytes | None:
        if url in self._seen:
            self.deduped += 1
            return None
        if self.reads >= self._max_reads:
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


class QualityBudget:
    """One run's allowance of whole-file decodes, with a byte ceiling and no repeats.

    The header reads answer "how big is it"; this answers "what is it" — sharp, flat, which
    colour, where the subject sits, whether the frame is drawn art, and how big the file really
    is. It is a different cost (a download, not a range request) so it gets its own, smaller
    allowance: `MAX_QUALITY_PER_RUN` pictures a run, one read per address, and nothing above
    `MAX_DECODE_BYTES`.
    """

    def __init__(
        self,
        fetch: DecodeFetch,
        *,
        max_reads: int = MAX_QUALITY_PER_RUN,
        max_bytes: int = MAX_DECODE_BYTES,
    ) -> None:
        self._fetch = fetch
        self._max_reads = max(0, max_reads)
        self._max_bytes = max(0, max_bytes)
        self._seen: set[str] = set()
        self.reads = 0
        self.skipped = 0

    async def fill(
        self, payload: Mapping[str, Any], *, subjects: SubjectBudget | None = None
    ) -> tuple[dict[str, Any], int]:
        return await record_quality(payload, self._read, subjects=subjects)

    async def _read(self, url: str) -> Decoded:
        if url in self._seen:
            self.skipped += 1
            return Decoded(skipped=True)
        if self.reads >= self._max_reads:
            self.skipped += 1
            return Decoded(skipped=True)
        self._seen.add(url)
        self.reads += 1
        read = await self._fetch(url)
        if read.body is not None and len(read.body) > self._max_bytes:
            return Decoded(refused=True)
        return read

    def stats(self) -> dict[str, int]:
        return {"decodes": self.reads, "skipped": self.skipped}


class SubjectBudget:
    """One run's allowance of subject passes, counted so a run can say what it did not read."""

    def __init__(self, max_reads: int = MAX_SUBJECTS_PER_RUN, max_enlarged: int = 4) -> None:
        self._max = max(0, max_reads)
        self.reads = 0
        self._max_enlarged = max(0, max_enlarged)
        self.enlarged = 0

    def admit_enlargement(self) -> bool:
        """Whether this run may spend one enlargement (a poster candidate costs ~1 s)."""
        if self.enlarged >= self._max_enlarged:
            return False
        self.enlarged += 1
        return True

    def admit(self) -> bool:
        """Whether this run may spend one subject pass."""
        if self.reads >= self._max:
            return False
        self.reads += 1
        return True

    def stats(self) -> dict[str, int]:
        return {"subjects": self.reads, "enlarged": self.enlarged}


def budget_for(http: httpx.AsyncClient) -> HeaderBudget:
    """One run's budget over the run's client: the header fetch is this module's business."""
    return HeaderBudget(_headers_from(http))


def desk_for(http: httpx.AsyncClient) -> QualityBudget:
    """One run's picture desk over the run's client: the decode is this module's business.

    The measurements the page reads (`contrast`, `sharpness`, the file's own size) are stated
    by a decode, and the ingest run is where a payload can get one: a stored version that was
    never measured leaves the paper guessing whether its plate paints at all.
    """
    return QualityBudget(_whole_from(http))


async def measure_changed(
    rows: list[dict[str, Any]],
    desk: QualityBudget,
    subjects: SubjectBudget | None = None,
) -> dict[str, int]:
    """Measure the pictures on the rows a run is about to insert, and only those.

    The same rule as `fill_changed`, for the same reason: an unchanged version's payload
    already states what its pictures are, so a repeat costs nothing. That also bounds the
    backfill: a version stored before the `whole` numbers existed gains them the next time its
    item changes, and not on a run that leaves it alone (the rule amendment 01 ships under).
    Called after the header pass: a range read fills a missing size cheaply, and the decode
    then states the file's own size, which outranks every claim about it.
    """
    for row in rows:
        payload = row.get("payload")
        if isinstance(payload, dict):
            row["payload"], _filled = await desk.fill(payload)
    return desk.stats()


async def fill_changed(rows: list[dict[str, Any]], budget: HeaderBudget) -> dict[str, int]:
    """Record picture sizes on the rows a run is about to insert, and only those.

    A version that is not being inserted is a version whose payload already states what its
    pictures are, so an unchanged item costs nothing on the next run — which is the whole
    reason this runs after the version diff rather than on every fetched item.
    """
    for row in rows:
        payload = row.get("payload")
        if isinstance(payload, dict):
            row["payload"], _filled = await budget.fill(payload)
    return budget.stats()


async def record_quality(
    payload: Mapping[str, Any],
    fetch: DecodeFetch,
    *,
    limit: int = MAX_PICTURES,
    subjects: SubjectBudget | None = None,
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
        measured, done = await _measured(dict(image), fetch, allowed=limit, subjects=subjects)
        # The dict goes back even when nothing was measured: a picture the address cannot
        # paint states `missing`, and this is the only path that carries that fact.
        updated["image"] = measured
        if done:
            filled += 1

    # The release page prints the show's extraLarge cover, not its card thumbnail. It
    # must be measured by the same desk or the hero cannot claim an honest size.
    extra = updated.get("image_extra_large")
    if isinstance(extra, Mapping) and filled < limit:
        measured_extra, done = await _measured(dict(extra), fetch, allowed=limit - filled)
        updated["image_extra_large"] = measured_extra
        if done:
            filled += 1

    body = updated.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        blocks: list[Any] = []
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image" and filled < limit:
                measured, done = await _measured(dict(block), fetch, allowed=1)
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
                    measured, done = await _measured(dict(picture), fetch, allowed=1)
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
    subjects: SubjectBudget | None = None,
) -> tuple[dict[str, Any], bool]:
    """One picture's dict, with what its pixels state, if it is not measured already."""
    if allowed <= 0 or all(picture.get(number) is not None for number in MEASURED_KEYS):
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
    _state_subject(picture, read.body or b"", subjects)
    _state_enlargement(picture, read.body or b"", subjects)
    if form_url is not None:
        # The probe's form is the file we measured, so it is the address we hold: the payload
        # states one address and one set of measurements, and they are about each other.
        picture["url"] = form_url
        picture.pop("best_form", None)
    _state_size(picture, quality, url)
    return picture, True


def _state_enlargement(
    picture: dict[str, Any], body: bytes, subjects: SubjectBudget | None
) -> None:
    """Enlarge a poster candidate when the run may, and state the size, the from-size and the
    sharpness measured on the crop the poster prints.

    The rule is the page's, not the model's: only a picture smaller than the plate it would fill and
    at least the smallest rung is a candidate; the budget is `MAX_ENLARGED_PER_RUN` a run. An
    enlargement never turns a soft frame sharp, so the sharpness is measured after it, on the crop,
    and the page still has to earn the size it now states.
    """
    from app.core import upscale
    from app.core.picture_quality import measure

    if subjects is None or not upscale.available():
        return
    width, height = picture.get("width"), picture.get("height")
    if not isinstance(width, int) or not isinstance(height, int):
        return
    if not upscale.should_enlarge(width, height):
        return
    if not subjects.admit_enlargement():
        return
    larger = upscale.enlarge(body)
    if larger is None:
        return
    crop, _ = upscale.crop_of(larger, _subject_box_of(picture))
    quality = measure(crop) if crop else None
    if quality is None:
        return
    big_width, big_height = (
        round(width * upscale.SCALE),
        round(height * upscale.SCALE),
    )
    picture["enlarged"] = {
        "from": [0, 0, width, height],
        "px": [0, 0, big_width, big_height],
        "sharpness": round(quality.sharpness, 3),
        "model": "realesr-general-x4v3",
    }


def _subject_box_of(picture: dict[str, Any]) -> tuple[float, float, float, float] | None:
    """The crop a poster prints: the subject's union box when one was measured, else the frame."""
    subject = picture.get("subject")
    if isinstance(subject, dict) and isinstance(subject.get("box"), list | tuple):
        box = tuple(float(value) for value in subject["box"])
        if len(box) == 4:
            return (box[0], box[1], box[2], box[3])
    return None


def _state_subject(picture: dict[str, Any], body: bytes, subjects: SubjectBudget | None) -> None:
    """State the picture's subject, when the run may spend one pass and the model is here.

    The mask goes on the payload with the box and the coverage; `facts.pictures.sized` lifts all
    three into the typed slot, so a page reads one fact family as it does every other.
    """
    from app.core.subject_mask import available, subject_of

    if subjects is None or not available() or not subjects.admit():
        return
    subject = subject_of(body)
    if subject is None:
        return
    picture["subject"] = {
        "box": list(subject.box),
        "coverage": subject.coverage,
        "mask": subject.mask,
        "figures": [
            {"box": list(figure.box), "coverage": figure.coverage} for figure in subject.figures
        ],
        "count": len(subject.figures),
        "source": "subject.mask.u2netp",
    }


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
        url=url, capacity=capacity, palette=palette, colour=quality.colour, measured=True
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


async def sized_item(raw: Mapping[str, Any], http: httpx.AsyncClient) -> dict[str, Any]:
    """One fetched item as the pool stores it, with its pictures' real sizes recorded.

    Ingest calls this and nothing else: the range request, the header and the payload copy
    are this module's business, and a failed read leaves the item exactly as it arrived.
    """
    payload, _filled = await record_sizes(raw["payload"], _headers_from(http))
    payload, _measured_count = await record_quality(
        payload, _whole_from(http), subjects=SubjectBudget()
    )
    return {**raw, "payload": payload}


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
    if not _stated(picture.get("width"), picture.get("height")):
        header = await fetch(url)
        size = size_of(header) if header is not None else None
        if size is not None:
            picture["width"], picture["height"] = size
            picture["px_source"] = "header"
            filled = True
    await _larger_forms(picture, fetch)
    return picture, filled


async def _larger_forms(picture: dict[str, Any], fetch: HeaderFetch) -> None:
    """State the largest form of this address that answered, when it beats the current size."""
    forms = larger_forms(picture.get("url") if isinstance(picture.get("url"), str) else None)
    if not forms:
        return
    own = _area((picture.get("width"), picture.get("height")))
    best: tuple[int, str, tuple[int, int]] | None = None
    for form in forms[:MAX_FORM_PROBES]:
        header = await fetch(form)
        size = size_of(header) if header is not None else None
        if size is None:
            continue
        area = _area(size)
        if area is None or (own is not None and area <= own):
            continue
        if best is None or area > best[0]:
            best = (area, form, size)
    if best is not None:
        picture["best_form"] = {"url": best[1], "width": best[2][0], "height": best[2][1]}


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
