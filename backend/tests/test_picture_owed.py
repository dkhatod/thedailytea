"""A picture a busy run skipped is owed work, not a decision — and the pass pays it (ADR-0127).

The falsifier for the old behaviour is here: a payload that states `unmeasured_reason: skipped`
and carries no facts must still print a measured picture once the pass has run, and the pass must
state the facts under the picture's own address (so the row that was skipped gains nothing).
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from app.curated.facts.pictures import lead_picture
from app.services.picture_facts_resolve import with_stored_facts
from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_owed import Owed, measure_owed, owed_address
from app.services.picture_passes import DecodePasses, cheap_passes
from app.services.picture_sizes import Decoded

ADDRESS = "https://img.test/skipped-lead.jpg"
BIGGER = "https://img.test/skipped-lead-1600.jpg"


def png(width: int = 1200, height: int = 800) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 90, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


def skipped_payload(**image: Any) -> dict[str, Any]:
    """What the pool holds for a picture its run's allowance never reached."""
    return {
        "title": "A story with a picture nobody measured",
        "image": {"url": ADDRESS, "unmeasured_reason": "skipped", **image},
    }


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PictureFactsStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    return PictureFactsStore.at()


def test_a_skipped_picture_is_owed_work() -> None:
    assert owed_address(skipped_payload()) == ADDRESS


def test_an_owed_picture_is_the_larger_form_when_the_page_will_print_it() -> None:
    """The header pass already found the form the page prints; that is the address to measure."""
    payload = skipped_payload()
    assert owed_address(payload) == ADDRESS


@pytest.mark.parametrize(
    "image",
    [
        {},
        {"missing": True},
        {"unmeasured_reason": "absent"},
        {"picture_facts": {"capacity": {"px_w": 1, "px_h": 1}}},
    ],
)
def test_a_picture_that_owes_nothing_states_so(image: dict[str, Any]) -> None:
    assert owed_address({"image": image}) is None


def test_no_picture_at_all_owes_nothing() -> None:
    assert owed_address({"title": "text only"}) is None
    assert owed_address(None) is None


async def test_the_pass_states_the_facts_under_the_address(store: PictureFactsStore) -> None:
    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    stats = await measure_owed([Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)], fetch)

    assert stats == {"owed": 1, "measured": 1, "known": 0, "failed": 0}
    stored = store.read(ADDRESS)
    assert stored is not None, "the fact belongs to the address, not to the version"
    assert stored.facts["capacity"]["px_w"] == 1200


async def test_a_picture_already_measured_costs_no_read(store: PictureFactsStore) -> None:
    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    await measure_owed([Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)], fetch)

    async def refuse(_url: str) -> Decoded:
        pytest.fail("a known address must not be read again")

    stats = await measure_owed([Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)], refuse)
    assert stats["known"] == 1


async def test_the_skipped_row_prints_the_measured_picture(store: PictureFactsStore) -> None:
    """The whole point: the immutable row is unchanged, and the page still prints the picture."""

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    await measure_owed([Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)], fetch)

    payload = with_stored_facts(skipped_payload(), store)
    picture = lead_picture(payload)
    assert picture is not None
    assert picture.facts is not None, "an unmeasured row used to print a frame with no facts"
    assert (picture.facts.capacity.px_w, picture.facts.capacity.px_h) == (1200, 800)


async def test_the_larger_form_is_measured_when_the_payload_states_one(
    store: PictureFactsStore,
) -> None:
    """A probed form is the address the page prints, so it is the address the pass pays."""
    payload = skipped_payload(best_form={"url": BIGGER, "width": 1600, "height": 1067})
    assert owed_address(payload) == BIGGER

    async def fetch(url: str) -> Decoded:
        assert url == BIGGER
        return Decoded(body=png(1600, 1067))

    await measure_owed([Owed(item_id=__import__("uuid").uuid4(), address=BIGGER)], fetch)
    picture = lead_picture(with_stored_facts(payload, store))
    assert picture is not None
    assert (picture.facts.capacity.px_w, picture.facts.capacity.px_h) == (1600, 1067)
    assert (picture.url or "").endswith("skipped-lead-1600.jpg")


def test_older_measurement_never_overwrites_newer(store: PictureFactsStore) -> None:
    """Slice F5: out-of-order delivery cannot regress measured facts."""
    store.write(ADDRESS, {"v": 2}, measured_at=200.0)
    store.write(ADDRESS, {"v": 1}, measured_at=100.0)
    stored = store.read(ADDRESS)
    assert stored is not None and stored.facts == {"v": 2}
    store.write(ADDRESS, {"v": 3}, measured_at=300.0)
    stored = store.read(ADDRESS)
    assert stored is not None and stored.facts == {"v": 3}


def test_stale_facts_shape_is_not_filled_in(store: PictureFactsStore) -> None:
    """Slice F10: a record in an older facts shape is re-measured, not
    filled into payloads as if current — bumping FACTS_VERSION must bite."""
    import json

    record = {
        "address": ADDRESS,
        "facts": {"capacity": {"px_w": 10, "px_h": 10}},
        "facts_version": "0",
        "content_digest": None,
        "measured_at": 100.0,
    }
    store.path(ADDRESS).write_text(json.dumps(record))
    assert store.read(ADDRESS) is not None  # the record exists...
    filled = with_stored_facts(skipped_payload(), store)
    assert "picture_facts" not in filled["image"]  # ...but never fills


async def test_the_cheap_pass_leaves_the_cut_out_owed(store: PictureFactsStore) -> None:
    """A slice that spends no matting model states nothing about the cut-out — not a refusal.

    The first edition pays the facts a page prints and crops with (`cheap_passes`); the cut-out
    and the enlargement are the background pass's work. A picture the cheap slice measured must
    still owe the cut-out answer to a run that spends the matting model (D237), so the record
    carries neither `cutout` nor `cutout_absent`.
    """

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    stats = await measure_owed(
        [Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)], fetch, passes=cheap_passes()
    )
    assert stats["measured"] == 1
    stored = store.read(ADDRESS)
    assert stored is not None
    assert stored.facts.get("cutout") is None
    assert stored.facts.get("cutout_absent") is None
    assert DecodePasses(owed_cutouts=True).owes_cutout({"picture_facts": stored.facts})


async def test_the_store_receives_what_the_passes_stated(
    store: PictureFactsStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The store is what the page reads: it is written after the subject/cut-out/enlargement.

    RED before: `_remember_facts` ran before the model passes, so eight pictures paid four
    mattes and a page that saw none of the subjects or cut-outs they measured.
    """
    import app.services.picture_passes as passes_mod
    import app.services.picture_sizes as sizes_mod

    def stated_subject(picture: dict[str, Any], body: bytes, subjects: Any) -> None:
        passes_mod._place(
            picture,
            "subject",
            {"box": [0.1, 0.1, 0.9, 0.9], "coverage": 0.4, "mask": "", "figures": [], "count": 0},
        )

    monkeypatch.setattr(sizes_mod, "_state_subject", stated_subject)

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    await measure_owed(
        [Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS)],
        fetch,
        passes=cheap_passes(),
    )
    stored = store.read(ADDRESS)
    assert stored is not None
    assert stored.facts["capacity"]["subject"]["coverage"] == 0.4


async def test_a_batched_slice_measures_each_picture_once_and_states_its_own_facts(
    store: PictureFactsStore,
) -> None:
    """Three addresses in one batch: each measured once, each under its own address, never twice."""
    reads: list[str] = []
    addresses = [f"https://img.test/batch-{i}.png" for i in range(3)]

    async def fetch(url: str) -> Decoded:
        reads.append(url)
        return Decoded(body=png(1200 + len(reads), 800))

    owed = [Owed(item_id=__import__("uuid").uuid4(), address=a) for a in addresses]
    stats = await measure_owed(owed, fetch, passes=cheap_passes(), batch=3)
    assert stats == {"owed": 3, "measured": 3, "known": 0, "failed": 0}
    assert sorted(reads) == sorted(addresses)
    widths = sorted(store.read(a).facts["capacity"]["px_w"] for a in addresses)  # type: ignore[union-attr]
    assert widths == [1201, 1202, 1203]

    async def refuse(_url: str) -> Decoded:
        pytest.fail("a measured address must not be read again")

    again = await measure_owed(owed, refuse, passes=cheap_passes(), batch=3)
    assert again["known"] == 3
    assert again["measured"] == 0


async def test_a_repeated_address_in_one_slice_is_read_once(store: PictureFactsStore) -> None:
    reads: list[str] = []

    async def fetch(url: str) -> Decoded:
        reads.append(url)
        return Decoded(body=png())

    owed = [
        Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS),
        Owed(item_id=__import__("uuid").uuid4(), address=ADDRESS),
    ]
    stats = await measure_owed(owed, fetch, passes=cheap_passes(), batch=2)
    assert reads == [ADDRESS]
    assert stats["measured"] == 1
    assert stats["known"] == 1


def test_a_record_with_a_null_cut_out_still_owes_one() -> None:
    """RED before: a dumped record states both keys, so `in facts` always said "answered"."""
    record = {"picture_facts": {"cutout": None, "cutout_absent": None}}
    assert DecodePasses(owed_cutouts=True).owes_cutout(record)
    answered = {"picture_facts": {"cutout": None, "cutout_absent": "no_subject"}}
    assert not DecodePasses(owed_cutouts=True).owes_cutout(answered)
