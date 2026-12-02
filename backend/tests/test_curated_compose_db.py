"""The curated engine in the compose path: a stored edition, its plans, and its refusal.

Step 5 of `docs/curated-edition-implementation-plan.md`, against a real Postgres. What is
proved here is the product's behaviour, not the engine's: `ComposeService` branches on
`profiles.composer`, a curated paper stores one page plan per frame and the editorial plan
with the critic's summary, every printed item gets a placement-less `edition_items` row, and
a refusal fails the job with a structured reason instead of falling back to legacy
(ADR-0089 §2, §3, §4, §5).
"""

from __future__ import annotations

import re

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.common import SCHEMA_VERSION
from app.db import Database
from app.repositories.reads import ReadRepository
from app.services.compose import ComposeService
from app.services.composer_record import ComposerBindingError, check_binding
from app.services.curated_compose import CURATED, CuratedFailure
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


def payload(title: str) -> dict[str, object]:
    """A feed entry the `rss` facts adapter reads: a body, a summary and a maker."""
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    items: int = 3,
    composer: str = CURATED,
) -> uuid.UUID:
    """A paper whose one source holds `items` feed entries, composed by `composer`.

    `seed_profile` and `seed_source` state the legacy defaults, so the two values the
    curated engine needs that no fixture names are set here: the engine, and a plugin id
    the facts builder has an adapter for.
    """
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await session.execute(
        text("UPDATE profiles SET composer = :c WHERE id = :p"),
        {"c": composer, "p": profile_id},
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    for index in range(items):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=payload(title),
        )
    await session.flush()
    return profile_id


async def compose(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    """One compose inside the test's transaction: the caller owns the commit, as in the worker."""
    return await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")


async def rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(record) for record in result.mappings().all()]


async def test_a_curated_paper_stores_its_plans_and_its_printed_items(
    session: AsyncSession,
) -> None:
    """One edition: the curated schema, its plan, one page plan per frame, one row per item."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user)
    edition_id = await compose(session, profile_id)

    [edition] = await rows(session, "SELECT * FROM editions WHERE id = :e", e=edition_id)
    assert edition["composer_version"] == f"curated/{SCHEMA_VERSION}"
    assert edition["layout_schema"] is None, "a curated edition has no legacy layout"
    assert edition["frozen_layout"]["engine"] == "curated"
    assert set(edition["composer_plan"]) == {"editorial", "critic", "left_out"}
    assert edition["composer_plan"]["editorial"]["edition_id"] == str(edition_id)

    plans = await rows(
        session,
        "SELECT frame_id, schema_version, page_plan FROM edition_page_plans"
        " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id",
        e=edition_id,
        u=user,
    )
    assert [plan["frame_id"] for plan in plans] == ["a4", "phone"]
    assert [plan["schema_version"] for plan in plans] == [int(SCHEMA_VERSION)] * 2
    a4 = plans[0]["page_plan"]
    assert a4["provenance"]["engine"] == "curated"
    assert edition["page_count"] == len(a4["pages"])

    items = await rows(
        session,
        "SELECT section_key, position, item_version_id, display, page FROM edition_items"
        " WHERE edition_id = :e ORDER BY section_key, position",
        e=edition_id,
    )
    printed = {
        primitive["item_id"]
        for page in a4["pages"]
        for primitive in page["primitives"]
        if primitive["item_id"] is not None
    }
    assert len(items) == len(printed)
    assert {item["page"] for item in items} == {None}, "a row without a page is not a placement"
    assert all(item["display"] == {} for item in items), "a curated row prints no legacy excerpt"
    assert {item["section_key"] for item in items} <= {"read", "watch", "listen", "ahead"}
    for section in {item["section_key"] for item in items}:
        positions = [item["position"] for item in items if item["section_key"] == section]
        assert positions == list(range(len(positions)))

    # The read path the row exists for: an article opened from a curated edition.
    item_id = await session.scalar(
        text(
            "SELECT v.item_id FROM edition_items ei JOIN item_versions v"
            " ON v.id = ei.item_version_id WHERE ei.edition_id = :e LIMIT 1"
        ),
        {"e": edition_id},
    )
    assert await ReadRepository(session, user_id=user).mark(edition_id, item_id)


async def test_the_same_pool_edits_to_the_same_plan_and_draws_the_same_pages(
    session: AsyncSession,
) -> None:
    """Determinism: one pool, one editorial plan, and page plans that differ only by edition."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user)
    first = await compose(session, profile_id)
    second = await compose(session, profile_id)

    stored = await rows(
        session,
        "SELECT edition_id, frame_id, page_plan FROM edition_page_plans"
        " WHERE user_id = :u ORDER BY frame_id, edition_id",
        u=user,
    )
    assert {record["edition_id"] for record in stored} == {first, second}
    for frame in ("a4", "phone"):
        plans = [record["page_plan"] for record in stored if record["frame_id"] == frame]
        assert len(plans) == 2
        assert _without_edition(plans[0]) == _without_edition(plans[1]), frame

    editorial = [
        json.dumps({**record["composer_plan"]["editorial"], "edition_id": ""}, sort_keys=True)
        for record in await rows(
            session,
            "SELECT composer_plan FROM editions WHERE profile_id = :p ORDER BY number",
            p=profile_id,
        )
    ]
    assert editorial[0] == editorial[1]
    # A second edition still numbers and dates as the paper does.
    numbers = [
        record["number"]
        for record in await rows(
            session,
            "SELECT number FROM editions WHERE profile_id = :p ORDER BY number",
            p=profile_id,
        )
    ]
    assert numbers == [1, 2]


def _without_edition(plan: dict) -> str:
    """One page plan as bytes, with the edition id blanked: the only input two differ in.

    `critic.score_binding.binding` is a hash of that same edition id, so it is blanked too:
    the paper is the claim, and the binding is the edition's witness, not a second paper.
    """
    text = json.dumps({**plan, "edition_id": ""}, sort_keys=True)
    return re.sub(r'"binding": "[0-9a-f]+"', '"binding": ""', text)


async def test_a_one_item_pool_composes(session: AsyncSession) -> None:
    """The smallest paper the engine can print: one item, both frames, one row."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user, items=1)
    edition_id = await compose(session, profile_id)
    plans = await rows(
        session, "SELECT 1 FROM edition_page_plans WHERE edition_id = :e", e=edition_id
    )
    assert len(plans) == 2, "one page plan per frame"
    items = await rows(session, "SELECT id FROM edition_items WHERE edition_id = :e", e=edition_id)
    assert len(items) == 1


async def test_a_sixty_item_pool_composes(session: AsyncSession) -> None:
    """A full day: sixty items still make one paper, and every printed item gets a row."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user, items=60)
    edition_id = await compose(session, profile_id)
    [edition] = await rows(session, "SELECT page_count FROM editions WHERE id = :e", e=edition_id)
    assert edition["page_count"] >= 1
    items = await rows(session, "SELECT id FROM edition_items WHERE edition_id = :e", e=edition_id)
    assert len(items) > 1


async def test_an_empty_pool_fails_without_writing_an_edition(
    session: AsyncSession,
) -> None:
    """Nothing arrived: the engine refuses, and the reason is structured, never a legacy row."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user, items=0)
    before = await rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile_id)
    with pytest.raises(CuratedFailure) as raised:
        async with session.begin_nested():
            await compose(session, profile_id)
    assert raised.value.reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "edit", "error": "edit"},
    }
    # The write is rolled back by the compose's own transaction, so the paper is unchanged.
    after = await rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile_id)
    assert after == before, "a refused curated paper must write no edition"


async def test_an_oversized_exhibit_leaves_no_partial_edition(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A real engine refusal reaches the database-backed compose path before any write."""
    from app.services.curated_compose import compose_plans
    from tests.test_curated_exhibit import STYLE, _plan, _story_facts

    user = await make_user(session)
    profile_id = await paper(session, user_id=user, items=1)
    before = await rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile_id)
    plan = _plan("reading")
    assert plan.lead is not None
    facts = _story_facts()
    lead = facts[plan.lead]
    facts[plan.lead] = lead.model_copy(update={"title": " ".join(["Democracy"] * 500)})

    def oversized(**_kwargs: object) -> object:
        return compose_plans(style=STYLE, editorial=plan, facts=facts, frames=("phone",))

    monkeypatch.setattr("app.services.curated_compose.compose_plans", oversized)
    with pytest.raises(CuratedFailure) as raised:
        async with session.begin_nested():
            await compose(session, profile_id)
    assert raised.value.reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
    }
    assert (
        await rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile_id) == before
    )


async def test_a_legacy_paper_stores_no_page_plan(session: AsyncSession) -> None:
    """The other engine is untouched by the dispatch: `8`, no plan, no page plan rows."""
    user = await make_user(session)
    profile_id = await paper(session, user_id=user, composer="legacy")
    edition_id = await compose(session, profile_id)
    [edition] = await rows(session, "SELECT * FROM editions WHERE id = :e", e=edition_id)
    assert edition["composer_version"] == "8"
    assert edition["composer_plan"] is None
    assert edition["layout_schema"] == 1
    stored = await rows(
        session, "SELECT 1 FROM edition_page_plans WHERE edition_id = :e", e=edition_id
    )
    assert stored == []


async def test_an_item_that_cannot_become_facts_is_recorded_not_hidden(
    session: AsyncSession,
) -> None:
    """An item the engine cannot read is left out of the pool, and the edition says so.

    The anti-goal this proves against is the edition that hides an item with no way to
    find it: the plan names every item it refused and why, and the critic's summary counts
    them, so a reader (or a reviewer) can ask what the paper could not read. Since plan
    §8.0 an unknown plugin is not unreadable — the generic adapter builds facts from the
    envelope (`facts.adapters.generic`) — so the item the engine truly cannot read is one
    that states no title at all.
    """
    user = await make_user(session)
    profile_id = await paper(session, user_id=user, items=2)
    # A source whose plugin the engine has no adapter for: it still prints (plan §8.0).
    unreadable = await seed_source(session, user_id=user, alias="beta")
    await link_source(
        session, user_id=user, profile_id=profile_id, source_id=unreadable, alias="beta"
    )
    mystery, _ = await seed_item(
        session,
        user_id=user,
        source_id=unreadable,
        external_id="mystery",
        title="A source nobody can read",
        url="https://example.test/mystery",
        published_at=NOW,
        payload={"anything": True},
    )
    # An item whose stored version states no title and whose payload states none either.
    readable = await session.scalar(
        text("SELECT source_id FROM profile_sources WHERE profile_id = :p"), {"p": profile_id}
    )
    untitled, _ = await seed_item(
        session,
        user_id=user,
        source_id=readable,
        external_id="untitled",
        title="",
        url="https://example.test/untitled",
        published_at=NOW,
        payload={"body": [{"kind": "paragraph", "text": "no title anywhere"}]},
    )
    edition_id = await compose(session, profile_id)

    [record] = await rows(session, "SELECT composer_plan FROM editions WHERE id = :e", e=edition_id)
    left_out = sorted(record["composer_plan"]["left_out"], key=lambda entry: entry["item_id"])
    assert [entry["item_id"] for entry in left_out] == [str(untitled)]
    assert {entry["reason"]["code"] for entry in left_out} == {"facts"}
    assert str(mystery) not in {entry["item_id"] for entry in left_out}
    for entry in left_out:
        assert entry["reason"]["kind"] == "refusal"
        assert set(entry["reason"]) == {"kind", "code", "params"}
    counts = {
        frame: summary["left_out"] for frame, summary in record["composer_plan"]["critic"].items()
    }
    assert counts == {"a4": 1, "phone": 1}
    # The paper still printed: a refusal of one item is not a refusal of the edition.
    assert await rows(session, "SELECT 1 FROM edition_items WHERE edition_id = :e", e=edition_id)


async def test_a_curated_version_without_a_plan_is_refused_before_the_write() -> None:
    """The binding rule covers the new engine: a claim with no artifact is refused."""
    check_binding(
        f"curated/{SCHEMA_VERSION}",
        {"editorial": {"schema_version": SCHEMA_VERSION}},
        {"a4": {"schema_version": SCHEMA_VERSION}},
    )
    with pytest.raises(ComposerBindingError):
        check_binding("curated/1", None)
    with pytest.raises(ComposerBindingError):
        check_binding("8", {"editorial": {}, "critic": {}})
