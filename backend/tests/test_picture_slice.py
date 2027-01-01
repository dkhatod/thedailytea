"""The picture slice's own rules: which passes it buys, the store after passes, and batching.

RED before (2026-12-17, `90565a148`): `pay_owed_for_paper` returned at once when the tick handed
`http=None` (the production shape), `_remember_facts` ran before the model passes so the store never
held a subject or a cut-out, `owes_cutout` read key presence on a record that always states both
keys, and the first-edition slice paid the matting model for leads the page never printed.
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_owed import (
    OWED_PER_INGEST,
    Owed,
    measure_owed,
    owed_address,
    pay_background,
    pay_first_edition,
    pay_owed_for_paper,
)
from app.services.picture_passes import DecodePasses, MatteBudget, SubjectBudget
from app.services.picture_sizes import Decoded

pytestmark = pytest.mark.heavy

ADDRESS = "https://img.test/slice-lead.jpg"


def png(width: int = 1200, height: int = 800) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 90, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PictureFactsStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    return PictureFactsStore.at()


def test_the_debt_is_owed_for_the_picture_address() -> None:
    assert owed_address({"image": {"url": ADDRESS}}) == ADDRESS


def test_a_record_with_a_null_cut_out_still_owes_one() -> None:
    """RED before: a dumped record states both keys, so `in facts` always said "answered"."""
    record = {"picture_facts": {"cutout": None, "cutout_absent": None}}
    assert DecodePasses(owed_cutouts=True).owes_cutout(record)
    answered = {"picture_facts": {"cutout": None, "cutout_absent": "no_subject"}}
    assert not DecodePasses(owed_cutouts=True).owes_cutout(answered)


async def test_the_cheap_pass_leaves_the_cut_out_owed(
    store: PictureFactsStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first edition states nothing about the cut-out — not a refusal: it stays owed.

    An empty model directory makes the machine's model irrelevant: CI has no 1.4 GB model files,
    and a cheap pass that never spent the model must leave the question open on either machine.
    """
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "no-models"))
    from app.services.picture_slice import cheap_passes

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    stats = await measure_owed(
        [Owed(item_id=uuid.uuid4(), address=ADDRESS)], fetch, passes=cheap_passes()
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
    """RED before: `_remember_facts` ran before the passes — 28 s of mattes, 0 facts stored."""
    import app.services.picture_passes as passes_mod
    from app.services.picture_slice import cheap_passes

    def stated_subject(picture: dict[str, Any], body: bytes, subjects: Any) -> None:
        passes_mod._place(
            picture,
            "subject",
            {"box": [0.1, 0.1, 0.9, 0.9], "coverage": 0.4, "mask": "", "figures": [], "count": 0},
        )

    monkeypatch.setattr(passes_mod, "_state_subject", stated_subject)

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png())

    await measure_owed([Owed(item_id=uuid.uuid4(), address=ADDRESS)], fetch, passes=cheap_passes())
    stored = store.read(ADDRESS)
    assert stored is not None
    assert stored.facts["capacity"]["subject"]["coverage"] == 0.4


async def test_a_batched_slice_measures_each_picture_once_and_states_its_own_facts(
    store: PictureFactsStore,
) -> None:
    """Three addresses in one batch: each measured once, each under its own address, never twice."""
    from app.services.picture_slice import cheap_passes

    reads: list[str] = []
    addresses = [f"https://img.test/batch-{i}.png" for i in range(3)]

    async def fetch(url: str) -> Decoded:
        reads.append(url)
        return Decoded(body=png(1200 + len(reads), 800))

    owed = [Owed(item_id=uuid.uuid4(), address=a) for a in addresses]
    stats = await measure_owed(owed, fetch, passes=cheap_passes(), batch=3)
    assert stats == {"owed": 3, "measured": 3, "known": 0, "failed": 0}
    assert sorted(reads) == sorted(addresses)
    widths = []
    for address in addresses:
        stored = store.read(address)
        assert stored is not None
        widths.append(stored.facts["capacity"]["px_w"])
    assert sorted(widths) == [1201, 1202, 1203]

    async def refuse(_url: str) -> Decoded:
        pytest.fail("a measured address must not be read again")

    again = await measure_owed(owed, refuse, passes=cheap_passes(), batch=3)
    assert again["known"] == 3
    assert again["measured"] == 0


async def test_a_repeated_address_in_one_slice_is_read_once(store: PictureFactsStore) -> None:
    from app.services.picture_slice import cheap_passes

    reads: list[str] = []

    async def fetch(url: str) -> Decoded:
        reads.append(url)
        return Decoded(body=png())

    owed = [
        Owed(item_id=uuid.uuid4(), address=ADDRESS),
        Owed(item_id=uuid.uuid4(), address=ADDRESS),
    ]
    stats = await measure_owed(owed, fetch, passes=cheap_passes(), batch=2)
    assert reads == [ADDRESS]
    assert stats["measured"] == 1
    assert stats["known"] == 1


async def test_the_two_slices_buy_their_own_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    """RED before: no slice split — the first edition paid the matte on the reader's path."""
    pay = AsyncMock()
    monkeypatch.setattr("app.services.picture_owed.pay_owed_for_paper", pay)
    user = uuid.uuid4()
    await pay_first_edition(cast(Any, object()), user_id=user, http=None)
    call = pay.await_args
    assert call is not None
    kwargs = call.kwargs
    assert kwargs["passes"].cutouts is False
    assert kwargs["passes"].enlarge is False
    pay.reset_mock()
    await pay_background(cast(Any, object()), user_id=user, http=None)
    call = pay.await_args
    assert call is not None
    kwargs = call.kwargs
    assert kwargs["limit"] == OWED_PER_INGEST
    assert kwargs["passes"].cutouts is True


async def test_pay_owed_for_paper_builds_a_client_when_the_tick_gave_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RED before: `http=None` returned at once, so the production worker decoded zero pictures."""
    from app.services.picture_slice import cheap_passes

    seen: dict[str, Any] = {}

    async def fake_pay_owed(session, *, user_id, fetch, limit, passes):
        seen["fetch"] = fetch
        seen["passes"] = passes
        return {"owed": 0, "measured": 0, "known": 0, "failed": 0}

    monkeypatch.setattr("app.services.picture_owed.pay_owed", fake_pay_owed)
    await pay_owed_for_paper(
        cast(Any, object()),
        user_id=uuid.uuid4(),
        http=None,
        passes=cheap_passes(),
    )
    assert seen, "the pass returned without building a client"
    assert callable(seen["fetch"])
    assert seen["passes"].cutouts is False


def test_cheap_passes_hold_the_slice_not_the_eager_cap() -> None:
    from app.services.picture_slice import background_passes, cheap_passes

    cheap = cheap_passes(limit=8)
    assert cheap.subject.stats()["subjects"] == 0
    assert [cheap.subject.admit() for _ in range(8)] == [True] * 8
    assert cheap.subject.admit() is False
    assert isinstance(cheap.matte, MatteBudget) and isinstance(cheap.subject, SubjectBudget)
    assert background_passes(limit=16).cutouts is True


async def test_a_batch_and_a_serial_slice_state_byte_identical_facts(
    store: PictureFactsStore,
) -> None:
    """Per-picture threads change the wall clock, never the facts: batch=1 and batch=3 agree."""
    import json

    from app.services.picture_slice import cheap_passes

    addresses = [f"https://img.test/det-{i}.png" for i in range(4)]
    bodies = {address: png(1200 + i * 40, 800) for i, address in enumerate(addresses)}

    async def fetch(url: str) -> Decoded:
        return Decoded(body=bodies[url])

    owed = [Owed(item_id=uuid.uuid4(), address=address) for address in addresses]

    async def facts_for(batch: int, root: Path) -> str:
        import os

        os.environ["DERIVED_PICTURE_DIR"] = str(root)
        await measure_owed(owed, fetch, passes=cheap_passes(4), batch=batch)
        facts = {}
        for address in addresses:
            stored = PictureFactsStore.at().read(address)
            assert stored is not None
            facts[address] = stored.facts
        return json.dumps(facts, sort_keys=True, default=str)

    serial = await facts_for(1, store.root.parent / "serial")
    threaded = await facts_for(3, store.root.parent / "threaded")
    assert serial == threaded
