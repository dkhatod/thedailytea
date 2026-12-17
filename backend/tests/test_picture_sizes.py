"""Recording a picture's real size in the payload: what is filled, what is left alone.

The fetch is a plain callable, so every test states the bytes it means and no test touches
the network. One rule per test: stated sizes stay, work is bounded, a broken picture is not
a broken source.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from app.repositories.pool import PoolRepository
from app.services.picture_sizes import (
    MAX_DECODE_BYTES,
    MAX_PICTURES,
    Decoded,
    HeaderBudget,
    record_quality,
    record_sizes,
)


def png(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
    )


def gif(width: int, height: int) -> bytes:
    return b"GIF89a" + width.to_bytes(2, "little") + height.to_bytes(2, "little") + b"\x00\x00\x00"


class Fetch:
    """A fetch that answers by URL and counts what it was asked for."""

    def __init__(self, answers: dict[str, bytes | None]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    async def __call__(self, url: str) -> bytes | None:
        self.asked.append(url)
        return self.answers.get(url)


@pytest.mark.asyncio()
async def test_a_lead_picture_gains_the_size_its_file_states() -> None:
    payload = {
        "title": "A day",
        "image": {"url": "https://example.test/lead.png", "alt": "a ferry"},
    }
    fetch = Fetch({"https://example.test/lead.png": png(1200, 630)})
    updated, filled = await record_sizes(payload, fetch)
    assert filled == 1
    assert updated["image"] == {
        "url": "https://example.test/lead.png",
        "alt": "a ferry",
        "width": 1200,
        "height": 630,
        "px_source": "header",
    }
    # A copy, not the caller's dict: a run that stores nothing has changed nothing.
    assert "width" not in payload["image"]


@pytest.mark.asyncio()
async def test_body_pictures_are_sized_too() -> None:
    payload = {
        "body": [
            {"kind": "paragraph", "text": "The harbour board met."},
            {"kind": "image", "url": "https://example.test/a.gif", "alt": ""},
            {"kind": "image", "url": "https://example.test/b.gif", "alt": ""},
        ]
    }
    fetch = Fetch(
        {"https://example.test/a.gif": gif(320, 180), "https://example.test/b.gif": gif(64, 48)}
    )
    updated, filled = await record_sizes(payload, fetch)
    assert filled == 2
    assert [block.get("width") for block in updated["body"]] == [None, 320, 64]
    assert [block.get("height") for block in updated["body"]] == [None, 180, 48]


@pytest.mark.asyncio()
async def test_a_stated_size_is_never_overwritten() -> None:
    """The source is the authority: a derivation does not outrank a fact."""
    payload = {"image": {"url": "https://example.test/lead.png", "width": 800, "height": 600}}
    fetch = Fetch({"https://example.test/lead.png": png(1200, 630)})
    updated, filled = await record_sizes(payload, fetch)
    assert filled == 0
    assert updated["image"] == payload["image"]
    assert fetch.asked == [], "a picture that states its size is not fetched at all"


@pytest.mark.asyncio()
async def test_a_picture_that_cannot_be_read_keeps_its_payload() -> None:
    """A broken image is not a broken source: the run continues, the payload is unchanged."""
    payload = {
        "image": {"url": "https://example.test/gone.png"},
        "body": [{"kind": "image", "url": "https://example.test/garbage.png"}],
    }
    fetch = Fetch(
        {"https://example.test/gone.png": None, "https://example.test/garbage.png": b"nope"}
    )
    updated, filled = await record_sizes(payload, fetch)
    assert filled == 0
    assert updated == payload


@pytest.mark.asyncio()
async def test_one_item_costs_a_bounded_number_of_header_reads() -> None:
    """A gallery cannot make one item a download spree."""
    urls = [f"https://example.test/{index}.png" for index in range(MAX_PICTURES + 3)]
    payload = {
        "image": {"url": urls[0]},
        "body": [{"kind": "image", "url": url} for url in urls[1:]],
    }
    fetch = Fetch({url: png(10, 10) for url in urls})
    updated, filled = await record_sizes(payload, fetch)
    assert filled == MAX_PICTURES
    assert len(fetch.asked) == MAX_PICTURES
    # The pictures past the budget keep what they had.
    assert "width" not in updated["body"][-1]


@pytest.mark.asyncio()
async def test_a_payload_with_no_picture_costs_no_fetch() -> None:
    payload = {"title": "A day", "body": [{"kind": "paragraph", "text": "Words."}]}
    fetch = Fetch({})
    updated, filled = await record_sizes(payload, fetch)
    assert filled == 0 and updated == payload and fetch.asked == []


# --- The run's budget (DK0377 round 4): a ceiling, no repeats, little concurrency -------


class Counting:
    """A fetch that answers a small PNG and records how many reads were in flight."""

    def __init__(self, *, delay: float = 0.0, answer: bytes | None = None) -> None:
        import asyncio

        self.asked: list[str] = []
        self.in_flight = 0
        self.peak = 0
        self._delay = delay
        self._answer = answer if answer is not None else png(10, 10)
        self._lock = asyncio.Lock()

    async def __call__(self, url: str) -> bytes | None:
        import asyncio

        async with self._lock:
            self.asked.append(url)
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
        try:
            if self._delay:
                await asyncio.sleep(self._delay)
            return self._answer
        finally:
            async with self._lock:
                self.in_flight -= 1


@pytest.mark.asyncio()
async def test_a_run_spends_at_most_its_allowance() -> None:
    """A feed of forty pictures is not forty reads: the ceiling is the run's, not the item's."""
    from app.services.picture_sizes import HeaderBudget

    fetch = Counting()
    budget = HeaderBudget(fetch, max_reads=2)
    payloads = [{"image": {"url": f"https://example.test/{i}.png"}} for i in range(5)]
    filled = 0
    for payload in payloads:
        _updated, done = await budget.fill(payload)
        filled += done
    assert fetch.asked == ["https://example.test/0.png", "https://example.test/1.png"]
    assert filled == 2
    assert budget.stats() == {"reads": 2, "deduped": 0, "skipped": 3}


@pytest.mark.asyncio()
async def test_a_url_repeated_across_items_is_read_once() -> None:
    """A stock picture printed by ten items is one file, so it is one read."""
    from app.services.picture_sizes import HeaderBudget

    fetch = Counting()
    budget = HeaderBudget(fetch, max_reads=64)
    payload = {"image": {"url": "https://example.test/same.png"}}
    for _ in range(3):
        await budget.fill(payload)
    assert fetch.asked == ["https://example.test/same.png"]
    assert budget.stats()["deduped"] == 2


@pytest.mark.asyncio()
async def test_only_a_few_reads_are_in_flight_at_once() -> None:
    """Four at a time, not forty: a picture host is not a job queue."""
    import asyncio

    from app.services.picture_sizes import HeaderBudget

    fetch = Counting(delay=0.02)
    budget = HeaderBudget(fetch, max_reads=64, concurrency=3)
    await asyncio.gather(
        *[
            budget.fill({"body": [{"kind": "image", "url": f"https://example.test/{i}.png"}]})
            for i in range(8)
        ]
    )
    assert fetch.peak <= 3, fetch.peak
    assert budget.stats()["reads"] == 8


@pytest.mark.asyncio()
async def test_a_runs_allowance_goes_to_the_addresses_a_sequential_pass_would_read() -> None:
    """Rows read together spend the ceiling in row order, not in the order the network answers.

    The ceiling is per run (64 reads on a busy feed); under concurrency the pictures that cross
    it must be the ones a row-by-row pass would have reached, or which picture gains a size
    would depend on which response came back first.
    """
    import asyncio

    from app.services.picture_sizes import fill_changed

    class Reversed(Counting):
        """A host whose later rows answer first."""

        async def __call__(self, url: str) -> bytes | None:
            row = int(url.split("/")[-1].split("_")[0].lstrip("r"))
            await asyncio.sleep(0.004 * (8 - row))
            return await super().__call__(url)

    def rows() -> list[dict[str, object]]:
        # Two pictures a row: the first picture of every row is asked for together, so the
        # second pictures race and an unpinned ceiling falls to whichever row answers first.
        return [
            {
                "payload": {
                    "image": {"url": f"https://example.test/r{i}_a.png"},
                    "body": [
                        {"kind": "paragraph", "text": "words"},
                        {"kind": "image", "url": f"https://example.test/r{i}_b.png"},
                    ],
                }
            }
            for i in range(8)
        ]

    fetch = Reversed()
    budget = HeaderBudget(fetch, max_reads=12)
    stats = await fill_changed(cast(list[dict[str, object]], rows()), budget)
    together = sorted(fetch.asked)

    control = Counting()
    control_budget = HeaderBudget(control, max_reads=12)
    for row in rows():
        await control_budget.fill(row["payload"])  # type: ignore[arg-type]
    assert together == sorted(control.asked), "the ceiling landed on other pictures"
    assert stats["reads"] == control_budget.stats()["reads"] == 12
    assert stats["skipped"] == control_budget.stats()["skipped"] == 4
    assert together == sorted(
        [f"https://example.test/r{i}_a.png" for i in range(6)]
        + [f"https://example.test/r{i}_b.png" for i in range(6)]
    )


@pytest.mark.asyncio()
async def test_a_runs_rows_spend_the_budgets_concurrency_together() -> None:
    """The rows a run is about to insert are sized concurrently, not one after another.

    The budget asks for four reads at once and keeps one read per address; `fill_changed` used
    to await each row in turn, so a run's peak was one and a busy feed paid every range read
    in sequence (measured: 24-36 reads, 2.0-4.3 s of one source's run).
    """
    import time

    from app.services.picture_sizes import MAX_CONCURRENT, fill_changed

    fetch = Counting(delay=0.03)
    budget = HeaderBudget(fetch, max_reads=64)
    rows: list[dict[str, object]] = [
        {"payload": {"image": {"url": f"https://example.test/{i}.png"}}} for i in range(8)
    ]
    started = time.perf_counter()
    stats = await fill_changed(cast(list[dict[str, object]], rows), budget)
    elapsed = time.perf_counter() - started
    assert stats["reads"] == 8
    assert fetch.peak == MAX_CONCURRENT, "the run never spent the budget's concurrency"
    assert elapsed < 8 * 0.03 / 2, f"eight 30 ms reads took {elapsed:.2f} s: they ran in sequence"
    # The values are the sequential pass's values: the same size on every row, same order of URLs.
    assert [r["payload"]["image"]["width"] for r in rows] == [10] * 8  # type: ignore[index]
    assert sorted(fetch.asked) == sorted(f"https://example.test/{i}.png" for i in range(8))


@pytest.mark.asyncio()
async def test_an_item_that_states_its_size_costs_nothing() -> None:
    """The second run of an unchanged item reads nothing: its payload already states the size."""
    from app.services.picture_sizes import HeaderBudget

    fetch = Counting()
    budget = HeaderBudget(fetch, max_reads=64)
    await budget.fill({"image": {"url": "https://example.test/a.png", "width": 800, "height": 600}})
    assert fetch.asked == []
    assert budget.stats()["reads"] == 0


def tiny_png() -> bytes:
    """A real, decodable picture: measure() must read it, so the fake fetch answers with one."""
    from io import BytesIO

    from PIL import Image

    out = BytesIO()
    Image.new("RGB", (160, 120), (90, 130, 170)).save(out, format="PNG")
    return out.getvalue()


def figure_png() -> bytes:
    """A figure on a ground, so a saliency model has something to find (a solid plate has none)."""
    from io import BytesIO

    from PIL import Image, ImageDraw

    image = Image.new("RGB", (480, 360), (16, 20, 28))
    draw = ImageDraw.Draw(image)
    draw.ellipse((150, 80, 330, 300), fill=(238, 230, 216))
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class Decoding:
    """A whole-file fetch that answers with the `Decoded` a test means."""

    def __init__(self, answers: dict[str, Decoded]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    async def __call__(self, url: str) -> Decoded:
        self.asked.append(url)
        return self.answers[url]


@pytest.mark.asyncio()
async def test_a_picture_is_measured_from_its_own_pixels() -> None:
    fetch = Decoding({"https://example.test/a.png": Decoded(tiny_png())})
    updated, _filled = await record_quality({"image": {"url": "https://example.test/a.png"}}, fetch)
    image = updated["image"]
    assert image["sharpness"] is not None and image["contrast"] is not None
    assert (image["width"], image["height"]) == (160, 120), "the file's own size, unstated before"
    assert not image.get("missing")


@pytest.mark.asyncio()
async def test_an_address_that_gives_no_picture_is_stated_missing() -> None:
    """A frame that will never fill is a fact the page must have (DK0402)."""
    fetch = Decoding({"https://example.test/gone.png": Decoded(empty=True)})
    updated, _filled = await record_quality(
        {"image": {"url": "https://example.test/gone.png"}}, fetch
    )
    assert updated["image"]["missing"] is True


@pytest.mark.asyncio()
async def test_a_transient_read_failure_states_nothing() -> None:
    """A timeout is not evidence the picture is absent: a dropped lead would be a loss."""
    fetch = Decoding({"https://example.test/a.png": Decoded()})
    updated, _filled = await record_quality({"image": {"url": "https://example.test/a.png"}}, fetch)
    assert updated["image"] == {"url": "https://example.test/a.png"}


@pytest.mark.asyncio()
async def test_bytes_that_are_not_a_picture_are_stated_missing() -> None:
    fetch = Decoding(
        {"https://example.test/page.png": Decoded(b"<!doctype html><title>no</title>")}
    )
    updated, _filled = await record_quality(
        {"image": {"url": "https://example.test/page.png"}}, fetch
    )
    assert updated["image"]["missing"] is True


@pytest.mark.asyncio()
async def test_a_file_too_large_to_decode_is_not_a_missing_picture() -> None:
    """A 12 MB photograph paints; only the desk's byte ceiling refused to measure it.

    Six real lead pictures on live 2026-11-16 are 3.7-12 MB (`void-survey.txt`). A cost
    decision is not a fact about the file: the payload keeps no `missing` and no number, and
    it states the one thing it does know — that a budget, not the file, held it back.
    """
    fetch = Decoding({"https://example.test/big.jpg": Decoded(refused=True)})
    updated, filled = await record_quality(
        {"image": {"url": "https://example.test/big.jpg"}}, fetch
    )
    assert updated["image"] == {
        "url": "https://example.test/big.jpg",
        "unmeasured_reason": "refused",
    }
    assert filled == 0
    assert MAX_DECODE_BYTES >= 8 * 1024 * 1024


@pytest.mark.asyncio()
async def test_a_skip_is_not_a_missing_picture() -> None:
    """A picture a pass did not reach is stated `skipped`, never `missing`.

    A budget is not a fact about the file (measured on live 2026-11-16: 19 pictures would have
    said `missing` before the rule was stated). The picture keeps its place and states only why
    it holds no number, so the next pass may measure it (ADR-0136); a `missing` is a fact the
    page cannot print over.
    """

    async def skip(url: str) -> Decoded:
        return Decoded(skipped=True)

    updated, filled = await record_quality({"image": {"url": "https://example.test/one.png"}}, skip)
    assert "missing" not in updated["image"]
    assert updated["image"] == {
        "url": "https://example.test/one.png",
        "unmeasured_reason": "skipped",
    }
    assert filled == 0


@pytest.mark.asyncio()
async def test_an_ingest_run_records_the_size_and_decodes_nothing() -> None:
    """The ingest writes the version fast: it records the header size and never decodes (ADR-0136).

    The paper composes from the stored payload *plus* the address's stored facts (ADR-0127), so a
    version the ingest never decodes still prints: the header size is a real size, and the worker's
    background and first-edition passes measure the quality off the reader's path.
    """
    import datetime as dt
    import uuid

    from app.services.ingest_store import store_batch

    class Pool:
        """Only what `store_batch` asks a pool: identity, latest hash, the insert."""

        def __init__(self) -> None:
            self.written: list[dict] = []

        async def resolve_item_ids(self, source_id, external_ids):
            return {name: f"item-{name}" for name in external_ids}

        async def latest_hashes(self, item_ids):
            return {}

        async def lock_items(self, item_ids):
            return None

        async def head_revisions(self, item_ids):
            return {}

        async def insert_versions(self, rows):
            self.written.extend(rows)

    pool = Pool()
    row = {
        "external_id": "one",
        "type": "article",
        "schema_version": "1",
        "title": "One",
        "url": "https://example.test/one",
        "canonical_url": None,
        "canonical_url_version": None,
        "published_at": None,
        "payload": {"image": {"url": "https://example.test/lead.png"}},
        "content_hash": "hash-1",
        "content_hash_version": 3,
    }
    # The ingest records the header size and nothing more: no decode, no quality numbers.
    await store_batch(
        cast(PoolRepository, pool),
        uuid.uuid4(),
        [row],
        dt.datetime.now(dt.UTC),
        HeaderBudget(Fetch({"https://example.test/lead.png": png(160, 120)})),
    )
    image = pool.written[0]["payload"]["image"]
    assert (image["width"], image["height"]) == (160, 120), "the header sized the picture"
    assert "sharpness" not in image and "contrast" not in image, "the ingest never decodes"


@pytest.mark.asyncio()
async def test_an_unchanged_row_is_neither_sized_nor_written() -> None:
    """An unchanged version already states its size: the ingest reads nothing and writes nothing."""

    class Pool:
        def __init__(self) -> None:
            self.written: list[dict] = []

        async def resolve_item_ids(self, source_id, external_ids):
            return {name: f"item-{name}" for name in external_ids}

        async def latest_hashes(self, item_ids):
            return {"item-one": "hash-1"}

        async def insert_versions(self, rows):
            self.written.extend(rows)

    class NoRead:
        """A header fetch that fails if the ingest asks it: an unchanged row must not be read."""

        def __init__(self) -> None:
            self.asked: list[str] = []

        async def __call__(self, url: str) -> bytes | None:
            self.asked.append(url)
            raise AssertionError("an unchanged row was read again")

    import datetime as dt
    import uuid

    from app.services.ingest_store import store_batch

    pool = Pool()
    headers = NoRead()
    row = {
        "external_id": "one",
        "type": "article",
        "schema_version": "1",
        "title": "One",
        "url": "https://example.test/one",
        "canonical_url": None,
        "canonical_url_version": None,
        "published_at": None,
        "payload": {"image": {"url": "https://example.test/lead.png"}},
        "content_hash": "hash-1",
        "content_hash_version": 3,
    }
    await store_batch(
        cast(PoolRepository, pool),
        uuid.uuid4(),
        [row],
        dt.datetime.now(dt.UTC),
        HeaderBudget(headers),
    )
    assert pool.written == [], "an unchanged row is not written"
    assert headers.asked == [], "an unchanged row is not read"


#: The measurements a decode states, as the payload spells them (ADR-0094 amendment 03 adds
#: `ink`, `flat` and `edge`, the numbers the `whole` rule reads).
WHOLE_NUMBERS = ("ink", "flat", "edge")


@pytest.mark.asyncio()
async def test_the_files_own_size_replaces_a_stated_size_the_bytes_contradict() -> None:
    """A source that states 500x500 for a 160x120 file spends 64 times the pixels it has.

    The decode is the truth `Picture.px_w` is read from, so the payload states the file's own
    size, and what it overruled is recorded as a structured reason rather than lost.
    """
    url = "https://example.test/a.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    updated, _filled = await record_quality(
        {"image": {"url": url, "width": 500, "height": 500}}, fetch
    )
    image = updated["image"]
    assert (image["width"], image["height"]) == (160, 120)
    assert image["size_corrected"] == {
        "kind": "signal",
        "code": "picture.size_corrected",
        "params": {
            "claim": "stated",
            "stated_w": 500,
            "stated_h": 500,
            "px_w": 160,
            "px_h": 120,
        },
    }


@pytest.mark.asyncio()
async def test_a_size_the_address_claims_is_corrected_too() -> None:
    """A CDN token is the facts' fallback (`facts.pictures.size_in_url`), and the file wins.

    The one wrong size a reader could see on a composed page was this kind: an address that
    said 500x500 for a 56x56 file, with nothing stated in the payload.
    """
    url = "https://example.test/lead_500x500.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    updated, _filled = await record_quality({"image": {"url": url}}, fetch)
    image = updated["image"]
    assert (image["width"], image["height"]) == (160, 120)
    assert image["size_corrected"]["params"] == {
        "claim": "address",
        "stated_w": 500,
        "stated_h": 500,
        "px_w": 160,
        "px_h": 120,
    }


@pytest.mark.asyncio()
async def test_an_address_whose_size_the_file_confirms_records_nothing() -> None:
    url = "https://example.test/lead_160x120.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    updated, _filled = await record_quality({"image": {"url": url}}, fetch)
    assert "size_corrected" not in updated["image"]


@pytest.mark.asyncio()
async def test_a_stated_size_the_file_confirms_records_nothing() -> None:
    """A fact that agrees with its measurement is not a correction: nothing is recorded."""
    url = "https://example.test/a.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    updated, _filled = await record_quality(
        {"image": {"url": url, "width": 160, "height": 120}}, fetch
    )
    assert "size_corrected" not in updated["image"]
    assert (updated["image"]["width"], updated["image"]["height"]) == (160, 120)


@pytest.mark.asyncio()
async def test_a_picture_measured_before_the_whole_numbers_is_read_again() -> None:
    """The fields grew after the first backfill; a picture that states four of the seven
    numbers is one the page cannot ask the `whole` question of. The gate is the field set,
    not "was this picture ever decoded", and this is the backfill for the stored corpus."""
    url = "https://example.test/a.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    payload = {
        "image": {
            "url": url,
            "width": 160,
            "height": 120,
            "sharpness": 0.5,
            "contrast": 0.5,
            "focus_x": 0.4,
            "focus_y": 0.6,
        }
    }
    updated, filled = await record_quality(payload, fetch)
    assert fetch.asked == [url]
    assert filled == 1
    for number in WHOLE_NUMBERS:
        assert updated["image"][number] is not None, number


@pytest.mark.asyncio()
async def test_a_picture_that_states_every_number_is_not_read_again() -> None:
    """One decode per picture: the desk is not a checkbox that runs on every ingest."""
    from app.curated.contracts.picture_facts import PictureCapacity, facts_for

    url = "https://example.test/a.png"
    fetch = Decoding({})
    payload = {
        "image": {
            "url": url,
            "width": 160,
            "height": 120,
            "sharpness": 0.5,
            "contrast": 0.5,
            "focus_x": 0.4,
            "focus_y": 0.6,
            "ink": 0.1,
            "flat": 0.2,
            "edge": 0.3,
            "palette": {"night": "#101a36", "accent": "#e0b26a", "ink": "#f2ecdd", "chroma": 0.4},
            "picture_facts": facts_for(
                url=url,
                capacity=PictureCapacity(px_w=160, px_h=120, sharpness=0.5, contrast=0.5),
                measured=True,
            ).model_dump(mode="json"),
        }
    }
    updated, filled = await record_quality(payload, fetch)
    assert fetch.asked == []
    assert filled == 0
    assert updated["image"] == payload["image"]


@pytest.mark.asyncio()
async def test_the_measured_whole_numbers_become_the_pictures_facts() -> None:
    """The consuming surface: ingest writes the numbers, `facts.pictures` reads them."""
    from app.curated.facts.pictures import lead_picture

    url = "https://example.test/a.png"
    fetch = Decoding({url: Decoded(tiny_png())})
    updated, _filled = await record_quality({"image": {"url": url}}, fetch)
    picture = lead_picture(updated)
    assert picture is not None
    assert (picture.px_w, picture.px_h) == (160, 120), "the file's size, not a guess"
    for number in WHOLE_NUMBERS:
        assert getattr(picture, number) is not None, number


@pytest.mark.asyncio()
async def test_a_decode_pass_states_a_subject_and_a_cut_out_answer(tmp_path, monkeypatch) -> None:
    """A decode spends its post-decode passes: it states the subject and a cut-out or its reason.

    MK1's regression, restated for ADR-0136: the decode is a standalone pass (the worker's
    background and first-edition), and a `DecodePasses` travels with it. The measured picture
    states where the subject is, and either a cut-out or the closed reason it has none. RED
    before the fix: the payload stated neither.
    """
    from app.services.picture_passes import DecodePasses

    # An empty model directory: the matte states `model_absent` on every machine alike, and a
    # test never spends eleven gigabytes of the owner's memory (the models are 1.4 GB, not in git).
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "no-models"))

    url = "https://example.test/lead.png"
    photos = Decoding({url: Decoded(figure_png())})
    payload, filled = await record_quality({"image": {"url": url}}, photos, passes=DecodePasses())
    assert filled == 1
    facts = payload["image"]["picture_facts"]
    assert facts["capacity"]["subject"] is not None, "the run spent no subject pass"
    stated = facts.get("cutout") or facts.get("cutout_absent")
    assert stated is not None, "a picture states a cut-out or why it has none, never neither"


async def test_stored_size_skips_header_and_form_probes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Slice F9: a headline-only change whose picture the store already
    measured re-probes nothing — no header read, no larger-form probes."""
    from app.services.picture_facts_store import PictureFactsStore
    from app.services.picture_sizes import _sized

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    url = "https://img.test/photo?w=320"
    PictureFactsStore.at().write(url, {"capacity": {"px_w": 640, "px_h": 480}})

    asked: list[str] = []

    async def fetch(u: str) -> bytes | None:
        asked.append(u)
        return None

    picture, filled = await _sized({"url": url}, fetch, allowed=1)
    assert (picture["width"], picture["height"]) == (640, 480)
    assert picture["px_source"] == "decoded"
    assert filled is True
    assert asked == []
