"""Recording a picture's real size in the payload: what is filled, what is left alone.

The fetch is a plain callable, so every test states the bytes it means and no test touches
the network. One rule per test: stated sizes stay, work is bounded, a broken picture is not
a broken source.
"""

from __future__ import annotations

import pytest

from app.services.picture_sizes import MAX_PICTURES, record_sizes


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
