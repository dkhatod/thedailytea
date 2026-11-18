"""Recording a picture's real size in the payload: what is filled, what is left alone.

The fetch is a plain callable, so every test states the bytes it means and no test touches
the network. One rule per test: stated sizes stay, work is bounded, a broken picture is not
a broken source.
"""

from __future__ import annotations

from typing import cast

import pytest

from app.repositories.pool import PoolRepository
from app.services.picture_sizes import (
    MAX_DECODE_BYTES,
    MAX_PICTURES,
    Decoded,
    QualityBudget,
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
    decision is not a fact about the file: the payload keeps no `missing` and no number.
    """
    fetch = Decoding({"https://example.test/big.jpg": Decoded(refused=True)})
    updated, filled = await record_quality(
        {"image": {"url": "https://example.test/big.jpg"}}, fetch
    )
    assert updated["image"] == {"url": "https://example.test/big.jpg"}
    assert filled == 0
    assert MAX_DECODE_BYTES >= 3 * 1024 * 1024


@pytest.mark.asyncio()
async def test_a_picture_a_run_reads_twice_is_not_stated_missing() -> None:
    """One address, two items: the second read is refused, not absent.

    A feed repeats a stock picture, so the budget reads an address once. The second item's
    picture must not gain `missing` from the budget's own refusal (measured on live
    2026-11-16: 19 pictures would have said so before the rule was stated).
    """

    class Answers:
        def __init__(self) -> None:
            self.asked = 0

        async def __call__(self, url: str) -> Decoded:
            self.asked += 1
            return Decoded(tiny_png())

    answers = Answers()
    budget = QualityBudget(answers, max_reads=64)
    first, _ = await budget.fill({"image": {"url": "https://example.test/one.png"}})
    second, _ = await budget.fill({"image": {"url": "https://example.test/one.png"}})
    assert "missing" not in first["image"]
    assert second["image"] == {"url": "https://example.test/one.png"}
    assert answers.asked == 1, "one address costs one decode in a run"


@pytest.mark.asyncio()
async def test_an_ingest_run_measures_the_versions_it_inserts() -> None:
    """The desk reaches the build path: a changed row's picture is measured before it lands.

    The facts the paper composes from are the stored payloads, so a measurement that never
    reaches a row is a fact the page does not have (DK0402 round 10: the corpus days' facts
    carried no contrast at all, because `record_quality` had no caller on ingest).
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

        async def insert_versions(self, rows):
            self.written.extend(rows)

    class Decoding:
        def __init__(self) -> None:
            self.asked: list[str] = []

        async def __call__(self, url: str) -> Decoded:
            self.asked.append(url)
            return Decoded(tiny_png())

    photos = Decoding()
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
    # The fake answers the three calls `store_batch` makes, not the whole repository: a cast
    # states that contract, where a real `PoolRepository` would need a database.
    await store_batch(
        cast(PoolRepository, pool),
        uuid.uuid4(),
        [row],
        dt.datetime.now(dt.UTC),
        desk=QualityBudget(photos),
    )
    assert photos.asked == ["https://example.test/lead.png"], "the desk never read the picture"
    image = pool.written[0]["payload"]["image"]
    assert image["sharpness"] is not None and image["contrast"] is not None
    assert (image["width"], image["height"]) == (160, 120)


@pytest.mark.asyncio()
async def test_a_row_that_is_not_inserted_costs_no_decode() -> None:
    """An unchanged version already states what its pictures are: the desk reads nothing."""

    class Pool:
        def __init__(self) -> None:
            self.written: list[dict] = []

        async def resolve_item_ids(self, source_id, external_ids):
            return {name: f"item-{name}" for name in external_ids}

        async def latest_hashes(self, item_ids):
            return {"item-one": "hash-1"}

        async def insert_versions(self, rows):
            self.written.extend(rows)

    async def fetch(url: str) -> Decoded:
        raise AssertionError("an unchanged version was decoded again")

    import datetime as dt
    import uuid

    from app.services.ingest_store import store_batch

    # A fake pool, narrowed to the contract `store_batch` uses: see the cast above.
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
    await store_batch(
        cast(PoolRepository, pool),
        uuid.uuid4(),
        [row],
        dt.datetime.now(dt.UTC),
        desk=QualityBudget(fetch),
    )
    assert pool.written == []
