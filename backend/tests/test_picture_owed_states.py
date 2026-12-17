"""The owed picture's states: pending/failure/success with reason, retry-after, fair order, key.

RED before (2026-12-18, `c9b96b43f`): `owed_rows` ordered by `item_id` and had no attempt ledger —
a failed or deferred picture was retried on every slice with no reason stated, a retry-after/backoff
could not exist, the owed state had no idempotency key beyond the address, and no function counted
what a paper owes. The ledger is `picture_owed_state` (one JSON per address+params key); the debt
derivation stays `owed_rows`.
"""

from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_owed import Owed, measure_owed, owed_rows
from app.services.picture_owed_state import (
    BACKOFF_SECONDS,
    DEFER_SECONDS,
    MAX_ATTEMPTS,
    OwedStateStore,
    cutout_params,
    facts_params,
    idempotency_key,
)
from app.services.picture_sizes import Decoded
from app.services.picture_slice import count_owed, owed_lead
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.support import make_user

pytestmark = pytest.mark.slow

ADDRESS = "https://img.test/states-lead.jpg"
SECOND = "https://img.test/states-second.jpg"
THIRD = "https://img.test/states-third.jpg"


def png(width: int = 400, height: int = 300) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 90, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> OwedStateStore:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    return OwedStateStore.at()


# --- The ledger's own states and clock ---------------------------------------


def test_the_key_is_the_address_plus_the_params(ledger: OwedStateStore) -> None:
    """Two needs of one address are two keys; the same pair is one key for ever."""
    facts = idempotency_key(ADDRESS, facts_params())
    assert facts == idempotency_key(ADDRESS, facts_params()), "same address+params, same key"
    cut = idempotency_key(ADDRESS, cutout_params("birefnet-portrait"))
    assert cut != facts, "a cut-out ask is not the facts ask"
    assert ledger.path(ADDRESS, facts_params()) != ledger.path(ADDRESS, cutout_params("x"))


def test_a_retry_after_does_not_burn_the_attempt_and_keeps_the_reason(
    ledger: OwedStateStore,
) -> None:
    """RED before: no deferral state — memory refusal or backoff had nowhere to carry a clock."""
    now = 1_000.0
    params = cutout_params("birefnet-portrait")
    reason = {"kind": "picture", "code": "memory_headroom", "params": {"peak_mb": 12000}}
    ledger.record_deferred(ADDRESS, params, reason, retry_after=now + DEFER_SECONDS, now=now)
    state = ledger.read(ADDRESS, params)
    assert state is not None
    assert state.phase == "pending"
    assert state.attempts == 0, "a deferral must not spend an attempt"
    assert state.reason == reason
    assert state.retry_after == now + DEFER_SECONDS
    assert not state.may_attempt(now + 1)
    assert state.may_attempt(now + DEFER_SECONDS + 1)
    # A second deferral still spends nothing.
    ledger.record_deferred(ADDRESS, params, reason, retry_after=now + 2 * DEFER_SECONDS, now=now)
    again = ledger.read(ADDRESS, params)
    assert again is not None and again.attempts == 0


def test_a_failure_spends_an_attempt_and_carries_a_backoff(ledger: OwedStateStore) -> None:
    now = 1_000.0
    reason = {"kind": "picture", "code": "transport", "params": {}}
    state = ledger.record_failure(ADDRESS, facts_params(), reason, now=now)
    assert state.phase == "failure"
    assert state.attempts == 1
    assert state.reason == reason
    assert state.retry_after == now + BACKOFF_SECONDS
    assert not state.may_attempt(now + BACKOFF_SECONDS - 1)
    assert state.may_attempt(now + BACKOFF_SECONDS + 1)
    second = ledger.record_failure(ADDRESS, facts_params(), reason, now=now + 100)
    assert second.attempts == 2
    assert (second.retry_after or 0.0) == pytest.approx(now + 100 + 2 * BACKOFF_SECONDS)
    done = ledger.record_failure(ADDRESS, facts_params(), reason, now=now + 1_000)
    while done.attempts < MAX_ATTEMPTS:
        done = ledger.record_failure(ADDRESS, facts_params(), reason, now=now + 1_000)
    assert not done.may_attempt(now + 100_000), "out of attempts stops the retry"
    assert ledger.read(ADDRESS, facts_params()) == done


def test_success_is_terminal_and_clears_the_clock(ledger: OwedStateStore) -> None:
    now = 1_000.0
    ledger.record_failure(ADDRESS, facts_params(), {"kind": "picture", "code": "x"}, now=now)
    ok = ledger.record_success(ADDRESS, facts_params(), now=now + 5)
    assert ok.phase == "success"
    assert ok.reason is None and ok.retry_after is None
    assert not ok.may_attempt(now + 100_000)
    assert ledger.read(ADDRESS, facts_params()) == ok


# --- measure_owed records what happened -------------------------------------


async def test_a_measured_picture_is_success_and_a_failed_read_states_its_reason(
    ledger: OwedStateStore,
) -> None:
    params = facts_params()

    async def good(_url: str) -> Decoded:
        return Decoded(body=png())

    await measure_owed([Owed(item_id=uuid.uuid4(), address=ADDRESS)], good)
    ok = ledger.read(ADDRESS, params)
    assert ok is not None and ok.phase == "success"

    async def refused(_url: str) -> Decoded:
        return Decoded(refused=True)

    await measure_owed([Owed(item_id=uuid.uuid4(), address=SECOND)], refused)
    bad = ledger.read(SECOND, params)
    assert bad is not None and bad.phase == "failure" and bad.attempts == 1
    assert bad.reason == {"kind": "picture", "code": "refused", "params": {}}
    assert bad.retry_after is not None and bad.retry_after > 0

    async def dead(_url: str) -> Decoded:
        return Decoded()

    await measure_owed([Owed(item_id=uuid.uuid4(), address=THIRD)], dead)
    transport = ledger.read(THIRD, params)
    assert transport is not None and transport.reason is not None
    assert transport.reason["code"] == "transport"


# --- The debt derivation: dedupe, lead, fair order, gating, count ------------


def _payload(url: str, **image: Any) -> dict[str, Any]:
    return {"title": f"story {url}", "image": {"url": url, **image}}


async def _paper(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    return profile


async def _seed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile: uuid.UUID,
    source: uuid.UUID,
    external_id: str,
    payload: dict[str, Any],
    created_at: datetime,
) -> None:
    await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id=external_id,
        title=f"item {external_id}",
        url=f"https://example.test/{external_id}",
        published_at=created_at,
        payload=payload,
        created_at=created_at,
    )


async def test_owed_rows_dedupes_an_address_shared_by_two_items_and_respects_the_limit(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The review's mutation: removing the address dedupe left every owning test green."""
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await _paper(session, user)
    source = await seed_source(session, user_id=user, alias="alpha")
    await link_source(session, user_id=user, profile_id=profile, source_id=source, alias="alpha")
    now = datetime.now(UTC)
    # A stock picture shared by two items, plus two distinct addresses, oldest first.
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="a1",
        payload=_payload(ADDRESS),
        created_at=now - timedelta(hours=3),
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="a2",
        payload=_payload(ADDRESS),
        created_at=now - timedelta(hours=2),
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="b1",
        payload=_payload(SECOND),
        created_at=now - timedelta(hours=1),
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="c1",
        payload=_payload(THIRD),
        created_at=now,
    )
    owed = await owed_rows(session, user_id=user, limit=10)
    assert [one.address for one in owed] == [ADDRESS, SECOND, THIRD], "one row per address"
    assert len({one.address for one in owed}) == 3
    limited = await owed_rows(session, user_id=user, limit=2)
    assert [one.address for one in limited] == [ADDRESS, SECOND]
    only = await owed_rows(session, user_id=user, limit=10, only={THIRD})
    assert [one.address for one in only] == [THIRD]


async def test_owed_rows_orders_oldest_owed_first(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RED before: `ORDER BY iv.item_id` — insertion order, not the age of the debt."""
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await _paper(session, user)
    source = await seed_source(session, user_id=user, alias="alpha")
    await link_source(session, user_id=user, profile_id=profile, source_id=source, alias="alpha")
    now = datetime.now(UTC)
    # Inserted newest first on purpose; the debt's age, not the item id, orders the slice.
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="new",
        payload=_payload(THIRD),
        created_at=now,
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="mid",
        payload=_payload(SECOND),
        created_at=now - timedelta(days=2),
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="old",
        payload=_payload(ADDRESS),
        created_at=now - timedelta(days=5),
    )
    owed = await owed_rows(session, user_id=user, limit=10)
    assert [one.address for one in owed] == [ADDRESS, SECOND, THIRD]


async def test_a_deferred_key_is_not_retried_until_its_clock_and_still_counted(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The state gate: a headroom deferral holds the slice, but the debt is still owed."""
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await _paper(session, user)
    source = await seed_source(session, user_id=user, alias="alpha")
    await link_source(session, user_id=user, profile_id=profile, source_id=source, alias="alpha")
    now = datetime.now(UTC)
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="a1",
        payload=_payload(ADDRESS),
        created_at=now - timedelta(hours=1),
    )
    await _seed(
        session,
        user_id=user,
        profile=profile,
        source=source,
        external_id="b1",
        payload=_payload(SECOND),
        created_at=now,
    )
    ledger = OwedStateStore.at()
    ledger.record_deferred(
        ADDRESS,
        facts_params(),
        {"kind": "picture", "code": "memory_headroom", "params": {}},
        retry_after=now.timestamp() + 600,
        now=now.timestamp(),
    )
    assert await count_owed(session, user_id=user) == 2, "deferred is still owed"
    gated = await owed_rows(session, user_id=user, limit=10, now=now.timestamp())
    assert [one.address for one in gated] == [SECOND], "the deferred key waits for its clock"
    later = await owed_rows(session, user_id=user, limit=10, now=now.timestamp() + 601)
    assert [one.address for one in later] == [ADDRESS, SECOND]
    # A measured address leaves both the slice and the count.
    store = PictureFactsStore.at()
    store.write(SECOND, {"capacity": {"px_w": 10, "px_h": 10}}, measured_at=now.timestamp())
    assert await count_owed(session, user_id=user) == 1


def test_owed_lead_reads_the_payloads_own_shape() -> None:
    """The review's mutation: replacing `owed_lead` with `return True` left every test green."""
    assert owed_lead({"image": {"url": ADDRESS}}, ADDRESS) is True
    assert owed_lead({"image_extra_large": {"url": SECOND}}, SECOND) is True
    bigger = {"image": {"url": ADDRESS, "best_form": {"url": SECOND}}}
    assert owed_lead(bigger, SECOND) is True, "the probed form is the lead's own address"
    body_only = {"image": {"url": ADDRESS}, "image_extra_large": {"url": SECOND}}
    assert owed_lead(body_only, SECOND) is True
    assert owed_lead({"image": {"url": ADDRESS}}, SECOND) is False, "a body still is not the lead"
    assert owed_lead(None, ADDRESS) is True, "no payload shape to say otherwise"
