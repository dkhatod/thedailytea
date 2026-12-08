"""A picture that holds no number says WHY, and a header read states a size it did not decode.

Before this, one code (`missing_file`) covered three different things: a run that would not spend
the bytes, a run whose allowance was spent, and a file that is genuinely gone. 204 items on the 13
real days read as broken files because of the first two (heavy-14's lead is 4 457 951 bytes against
a 3 MB ceiling). The page must be able to print the difference, and a size read from a file's own
header must say it came from the header, not from a claim.
"""

from __future__ import annotations

import io
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import ClassVar

from PIL import Image

from app.core.image_size import size_of
from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from app.curated.facts.pictures import lead_picture, sized
from app.services import picture_sizes
from app.services.picture_sizes import (
    MAX_DECODE_BYTES,
    Decoded,
    _measured,
    record_quality,
    record_sizes,
)

type Fetch = Callable[[str], Awaitable[Decoded]]


def _jpeg(size: tuple[int, int] = (64, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (30, 120, 200)).save(buffer, format="JPEG")
    return buffer.getvalue()


def _answering(read: Decoded) -> Fetch:
    async def fetch(_url: str) -> Decoded:
        return read

    return fetch


def _serving(body: bytes) -> Fetch:
    async def fetch(_url: str) -> Decoded:
        return Decoded(body=body)

    return fetch


async def test_a_cost_decision_is_a_reason_not_a_missing_file() -> None:
    payload = {"image": {"url": "https://example.test/big.jpg"}}
    measured, _ = await record_quality(payload, _answering(Decoded(refused=True)))
    image = measured["image"]
    assert image["unmeasured_reason"] == "refused"
    assert "missing" not in image


async def test_an_allowance_spent_is_a_different_reason_from_a_ceiling() -> None:
    payload = {"image": {"url": "https://example.test/already-read.jpg"}}
    measured, _ = await record_quality(payload, _answering(Decoded(skipped=True)))
    assert measured["image"]["unmeasured_reason"] == "skipped"


async def test_an_answered_address_with_no_picture_is_absent() -> None:
    payload = {"image": {"url": "https://example.test/gone.jpg"}}
    measured, _ = await record_quality(payload, _answering(Decoded(empty=True)))
    assert measured["image"]["missing"] is True
    assert measured["image"]["unmeasured_reason"] == "absent"


async def test_a_decoded_picture_states_that_its_size_came_from_the_decode() -> None:
    payload = {"image": {"url": "https://example.test/photo.jpg"}}
    measured, filled = await record_quality(payload, _serving(_jpeg((64, 48))))
    assert filled == 1
    assert measured["image"]["px_source"] == "decoded"
    picture = lead_picture(measured)
    assert picture is not None
    assert picture.facts.capacity.px_source == "decoded"


async def test_a_header_read_states_that_its_size_came_from_the_header() -> None:
    """A range read fills the size and says so; a JPEG's own size is inside its first kB."""

    async def fetch(_url: str) -> bytes:
        return _jpeg((321, 123))[:2048]

    payload = {"image": {"url": "https://example.test/photo.jpg"}}
    sized_payload, filled = await record_sizes(payload, fetch)
    image = sized_payload["image"]
    assert filled == 1
    assert (image["width"], image["height"]) == (321, 123)
    assert image["px_source"] == "header"
    picture = lead_picture(sized_payload)
    assert picture is not None
    assert picture.facts.capacity.px_source == "header"


async def test_a_header_read_that_answers_nothing_states_nothing() -> None:
    async def fetch(_url: str) -> bytes:
        return b"\x00" * 16

    payload = {"image": {"url": "https://example.test/photo.jpg"}}
    unchanged, filled = await record_sizes(payload, fetch)
    assert filled == 0
    assert "width" not in unchanged["image"]


def test_the_reason_reaches_the_facts_and_never_a_measured_picture() -> None:
    picture = lead_picture(
        {"image": {"url": "https://example.test/big.jpg", "unmeasured_reason": "refused"}}
    )
    assert picture is not None
    assert picture.facts.affordance.unmeasured_reason == "refused"
    # A word outside the closed set is no reason at all.
    other = lead_picture(
        {"image": {"url": "https://example.test/x.jpg", "unmeasured_reason": "nope"}}
    )
    assert other is not None
    assert other.facts.affordance.unmeasured_reason is None
    # A measured picture has nothing to explain: a reason with no absence is a second truth.
    measured = sized(
        url="https://example.test/x.jpg", width=800, height=600, unmeasured_reason="refused"
    )
    assert measured is not None
    assert measured.facts.affordance.unmeasured_reason is None
    capacity = PictureCapacity(px_w=800, px_h=600)
    facts = facts_for(url="https://example.test/x.jpg", capacity=capacity)
    assert facts.affordance.unmeasured_reason is None


async def test_the_picture_keeps_its_place_when_the_budget_says_no() -> None:
    measured, done = await _measured(
        {"url": "https://example.test/x.jpg"}, _answering(Decoded(refused=True)), allowed=1
    )
    assert done is False
    assert measured["unmeasured_reason"] == "refused"


def test_the_decoder_ceiling_is_8_mb_because_the_real_leads_are_4() -> None:
    """Measured: heavy-14's theverge lead answers `Content-Length: 4 457 951`."""
    assert MAX_DECODE_BYTES == 8 * 1024 * 1024
    assert MAX_DECODE_BYTES > 4_457_951


async def test_a_four_megabyte_file_is_decoded_where_the_old_ceiling_refused_it() -> None:
    """The ceiling's falsifier: the same 4 MB stream, through the pass's own whole-file read.

    The decode lives in the worker's background and first-edition passes, not the ingest (ADR-0136);
    `_whole_from` is the read they spend, and its ceiling is the guard this test states.
    """

    class _Response:
        status_code: int = 200
        headers: ClassVar[dict[str, str]] = {}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"\xff" * (4 * 1024 * 1024)

    class _Stream:
        async def __aenter__(self) -> _Response:
            return _Response()

        async def __aexit__(self, *_args: object) -> None:
            return None

    class _Client:
        def stream(self, *_args: object, **_kwargs: object) -> _Stream:
            return _Stream()

    read = await picture_sizes._whole_from(_Client())("https://example.test/lead.jpg")  # type: ignore[arg-type]
    assert read.refused is False
    assert read.body is not None
    assert len(read.body) == 4 * 1024 * 1024


def test_the_header_parser_reads_a_jpegs_own_size() -> None:
    """The one function the header path relies on, proved on real bytes, not on a name."""
    assert size_of(_jpeg((321, 123))) == (321, 123)
    assert size_of(b"not a picture") is None


def test_the_two_new_reasons_are_readable_by_a_form_row() -> None:
    from app.curated.contracts.form_route import FACT_PATHS

    assert "facts.picture.facts.affordance.unmeasured_reason" in FACT_PATHS
    assert "facts.picture.facts.capacity.px_source" in FACT_PATHS
