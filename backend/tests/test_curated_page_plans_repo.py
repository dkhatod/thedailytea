"""The curated engine's scoped reads: page plans, the editor's memory, a source's plugin.

Three reads that only the curated path makes, each proved where it is used: a page plan is
written once and read back per frame, another reader cannot see it, a second plan for one
frame is refused, the history is ids and days inside a window, and a source's plugin is
what selects a facts adapter (`ADR-0089 §3`, design §7.3).
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.curated_history import CuratedHistoryRepo
from app.repositories.editions import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.source_plugins import SourcePluginRepo
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)

PLAN: dict[str, object] = {
    "schema_version": "1",
    "edition_id": "e1",
    "frame_id": "a4",
    "pages": [],
}


async def edition(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """A stored edition row to hang plans on, and its paper. No compose: the row is enough."""
    profile_id = await seed_profile(session, user_id=user_id)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', 'ready', '{}'::jsonb, '{}'::jsonb,"
            " 'curated/1', :u)"
        ),
        {"e": edition_id, "p": profile_id, "d": NOW.date(), "now": NOW, "u": user_id},
    )
    await session.flush()
    return profile_id, edition_id


@pytest.mark.parametrize("schema_version", ["1", "2", "3"])
async def test_a_plan_is_stored_once_and_read_by_frame(
    session: AsyncSession, schema_version: str
) -> None:
    """The scoped repository returns both stored versions unchanged."""
    user = await make_user(session)
    _, edition_id = await edition(session, user_id=user)
    repo = EditionPagePlanRepo(session, user_id=user)
    plan = {**PLAN, "schema_version": schema_version}
    await repo.add(edition_id=edition_id, plans={"a4": plan})
    assert await repo.read(edition_id=edition_id, frame_id="a4") == plan
    assert await repo.read(edition_id=edition_id, frame_id="phone") is None


async def test_a_second_plan_for_one_frame_is_refused(session: AsyncSession) -> None:
    """Append-only: the primary key refuses a rewrite instead of replacing the plan."""
    user = await make_user(session)
    _, edition_id = await edition(session, user_id=user)
    repo = EditionPagePlanRepo(session, user_id=user)
    await repo.add(edition_id=edition_id, plans={"a4": PLAN})
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await repo.add(edition_id=edition_id, plans={"a4": {**PLAN, "edition_id": "e2"}})
    assert await repo.read(edition_id=edition_id, frame_id="a4") == PLAN


async def test_another_readers_edition_has_no_plan(session: AsyncSession) -> None:
    """Repo scoping: the same edition id under another reader reads as absent, never as a leak."""
    owner = await make_user(session)
    other = await make_user(session)
    _, edition_id = await edition(session, user_id=owner)
    await EditionPagePlanRepo(session, user_id=owner).add(edition_id=edition_id, plans={"a4": PLAN})
    assert (
        await EditionPagePlanRepo(session, user_id=other).read(edition_id=edition_id, frame_id="a4")
        is None
    )


async def test_the_page_plans_die_with_their_edition(session: AsyncSession) -> None:
    """The row is the edition's: deleting the edition takes the plans with it."""
    user = await make_user(session)
    _, edition_id = await edition(session, user_id=user)
    repo = EditionPagePlanRepo(session, user_id=user)
    await repo.add(edition_id=edition_id, plans={"a4": PLAN, "phone": PLAN})
    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": edition_id})
    assert await repo.read(edition_id=edition_id, frame_id="a4") is None


async def test_a_wire_slice_is_stored_once_and_scoped_by_the_reader(
    session: AsyncSession,
) -> None:
    """The precompressed slice rows are write-once, reader-scoped and die with the edition."""
    owner = await make_user(session)
    other = await make_user(session)
    _, edition_id = await edition(session, user_id=owner)
    repo = EditionPagePlanRepo(session, user_id=owner)
    artifacts = [
        {"frame_id": "a4", "page_n": 0, "gzip": b"\x1f\x8bwhole", "etag": '"whole"'},
        {"frame_id": "a4", "page_n": 1, "gzip": b"\x1f\x8bpage", "etag": '"page"'},
    ]
    await repo.add_wire(edition_id=edition_id, artifacts=artifacts)
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=0) == (
        b"\x1f\x8bwhole",
        '"whole"',
    )
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=1) == (
        b"\x1f\x8bpage",
        '"page"',
    )
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=2) is None
    assert (
        await EditionPagePlanRepo(session, user_id=other).read_wire(
            edition_id=edition_id, frame_id="a4", page_n=0
        )
        is None
    )
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await repo.add_wire(edition_id=edition_id, artifacts=[artifacts[0]])
    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": edition_id})
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=0) is None


async def test_the_history_is_ids_and_days_inside_a_window(session: AsyncSession) -> None:
    """What the paper printed in the window, and what the reader opened, by id only."""
    user = await make_user(session)
    profile_id, edition_id = await edition(session, user_id=user)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    item_id, version_id = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="entry-1",
        title="Harbour note",
        url="https://example.test/1",
        published_at=NOW,
    )
    await EditionWriteRepo(session).add_items(
        [
            {
                "edition_id": edition_id,
                "user_id": user,
                "section_key": "read",
                "position": 0,
                "item_version_id": version_id,
                "display": {},
                "reasons": [{"kind": "limit", "code": "printed", "params": {}}],
            }
        ]
    )
    await session.execute(
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at)"
            " VALUES (:u, :e, :i, :at)"
        ),
        {"u": user, "e": edition_id, "i": item_id, "at": NOW},
    )
    repo = CuratedHistoryRepo(session, user_id=user)
    memory = await repo.read(profile_id=profile_id, since=NOW.replace(day=1))
    assert memory.featured == {str(item_id): NOW.date()}
    assert memory.opened == frozenset({str(item_id)})
    # Outside the window the paper remembers nothing: the history never guesses.
    later = await repo.read(profile_id=profile_id, since=NOW.replace(day=14))
    assert later.featured == {} and later.opened == frozenset()
    # Another reader's memory is empty, never theirs.
    stranger = await CuratedHistoryRepo(session, user_id=await make_user(session)).read(
        profile_id=profile_id, since=NOW.replace(day=1)
    )
    assert stranger.featured == {} and stranger.opened == frozenset()


async def test_opened_in_another_paper_is_not_this_papers_history(
    session: AsyncSession,
) -> None:
    """Slice D: the same version printed in papers A and B, opened only in
    B, is B's history — never A's. Featured (printed) is per paper too."""
    user = await make_user(session)
    paper_a, edition_a = await edition(session, user_id=user)
    paper_b, edition_b = await edition(session, user_id=user)
    source_id = await seed_source(session, user_id=user, alias="shared")
    item_id, version_id = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="shared-1",
        title="Shared piece",
        url="https://example.test/shared",
        published_at=NOW,
    )
    for edition_id in (edition_a, edition_b):
        await EditionWriteRepo(session).add_items(
            [
                {
                    "edition_id": edition_id,
                    "user_id": user,
                    "section_key": "read",
                    "position": 0,
                    "item_version_id": version_id,
                    "display": {},
                    "reasons": [{"kind": "limit", "code": "printed", "params": {}}],
                }
            ]
        )
    await session.execute(
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at)"
            " VALUES (:u, :e, :i, :at)"
        ),
        {"u": user, "e": edition_b, "i": item_id, "at": NOW},
    )
    repo = CuratedHistoryRepo(session, user_id=user)
    since = NOW.replace(day=1)
    memory_a = await repo.read(profile_id=paper_a, since=since)
    memory_b = await repo.read(profile_id=paper_b, since=since)
    assert memory_a.featured == {str(item_id): NOW.date()}
    assert memory_b.featured == {str(item_id): NOW.date()}
    assert memory_a.opened == frozenset()
    assert memory_b.opened == frozenset({str(item_id)})


async def test_a_preview_does_not_become_feature_history(session: AsyncSession) -> None:
    """A listed preview stays eligible; only the editorial feature was featured."""
    user = await make_user(session)
    profile_id = await seed_profile(session, user_id=user)
    source_id = await seed_source(session, user_id=user, alias="history")
    feature_id, feature_version = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="feature",
        title="Feature",
        url="https://example.test/feature",
        published_at=NOW,
    )
    preview_id, preview_version = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="preview",
        title="Preview",
        url="https://example.test/preview",
        published_at=NOW,
    )
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, composer_plan, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', 'ready', '{}'::jsonb, '{}'::jsonb,"
            " 'curated/12', CAST(:plan AS jsonb), :u)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "d": NOW.date(),
            "now": NOW,
            "u": user,
            "plan": json.dumps({"editorial": {"features": [{"item_id": str(feature_id)}]}}),
        },
    )
    await EditionWriteRepo(session).add_items(
        [
            {
                "edition_id": edition_id,
                "user_id": user,
                "section_key": "read",
                "position": position,
                "item_version_id": version,
                "display": {},
                "reasons": [{"kind": "limit", "code": "printed", "params": {}}],
            }
            for position, version in enumerate((feature_version, preview_version))
        ]
    )
    memory = await CuratedHistoryRepo(session, user_id=user).read(
        profile_id=profile_id, since=NOW.replace(day=1)
    )
    assert memory.featured == {str(feature_id): NOW.date()}
    assert str(preview_id) not in memory.featured

    # The real editor must be able to select yesterday's preview, not yesterday's feature.
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.editor import History
    from app.curated.editor.select import select
    from tests.curated_editor_fixtures import edition as editor_edition
    from tests.curated_editor_fixtures import facts, house_bids

    candidates = [
        facts(str(item_id), title=f"Story {index}", minutes=5, words=700, published=NOW)
        for index, item_id in enumerate((feature_id, preview_id))
    ]
    selected = select(
        editor_edition(
            *candidates,
            day=NOW.replace(day=14).date(),
            history=History(featured=memory.featured, opened=memory.opened),
        ),
        fallback=False,
        cut_rule=HOUSE_RULE,
        bids=house_bids(),
    )
    assert [placement.item.item_id for placement in selected] == [str(preview_id)]


async def test_a_sources_plugin_is_read_for_the_facts_builder(session: AsyncSession) -> None:
    """The plugin id, scoped: it is what chooses an adapter, and it is never another reader's."""
    user = await make_user(session)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    plugins = await SourcePluginRepo(session, user_id=user).plugins([source_id])
    assert plugins == {source_id: "rss"}
    other = await make_user(session)
    stranger = await SourcePluginRepo(session, user_id=other).plugins([source_id])
    assert stranger == {}
