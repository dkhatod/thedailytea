"""HTTP surface of paper settings v5: the Library, one source link, and Memory.

**Written before the implementation** (TDD). Real Postgres, real routes, real
sessions. Every case names the scope it falsifies: two readers, two papers of
one reader, and the account source that survives a paper's removal.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from app.repositories.sources import SourceRepository
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
NOW = datetime(2026, 10, 18, 6, 0, tzinfo=UTC)
_CREATED: list[uuid.UUID] = []

# Routes commit, so the session's rollback cannot clear these rows. Delete each
# owned table before its owner: a paper pins its sources, an edition pins its
# items, and a read pins its edition.
_SWEEP = (
    "DELETE FROM item_reads WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_page_plans WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    await app.state.engine.dispose()
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
        _CREATED.clear()
    await session.commit()


async def _reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session, username=f"t{uuid.uuid4().hex[:12]}", password="abcd")
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {
            "u": user_id,
            "h": digest,
            "e": datetime.now(UTC) + timedelta(days=1),
        },
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)
    _CREATED.append(user_id)
    return user_id


async def _paper(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    return await seed_profile(session, user_id=user_id)


async def _source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    papers: tuple[uuid.UUID, ...],
    alias: str,
    tags: tuple[str, ...] = (),
    desk: str | None = None,
    treatment: str | None = None,
) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias=alias, tags=tags)
    for paper_id in papers:
        await link_source(
            session, user_id=user_id, profile_id=paper_id, source_id=source_id, alias=alias
        )
        if desk is not None or treatment is not None:
            await session.execute(
                text(
                    "UPDATE profile_sources SET desk = :d, treatment = :t"
                    " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
                ),
                {"d": desk, "t": treatment, "u": user_id, "p": paper_id, "s": source_id},
            )
    await session.flush()
    return source_id


async def _link(
    session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> dict[str, object] | None:
    row = await session.execute(
        text(
            "SELECT desk, treatment, muted FROM profile_sources"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
        ),
        {"u": user_id, "p": paper_id, "s": source_id},
    )
    record = row.mappings().first()
    return dict(record) if record is not None else None


async def _composed(
    session: AsyncSession, *, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    _item_id, _version = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"m{uuid.uuid4().hex[:10]}",
        title="A story in the paper",
        url=f"https://m.example/{uuid.uuid4().hex[:10]}",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    edition_id = await ComposeService(session).compose(paper_id, now=NOW, trigger="manual")
    await session.commit()
    rows = await session.execute(
        text(
            "SELECT v.item_id FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e ORDER BY ei.position"
        ),
        {"e": edition_id},
    )
    return edition_id, [row[0] for row in rows]


async def test_library_page_maps_paper_choices_summary_and_keyset(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    paper_id = await _paper(session, user_id)
    changed = await _source(
        session,
        user_id=user_id,
        papers=(paper_id,),
        alias="alpha",
        tags=("morning",),
        desk="News",
        treatment="always_feature",
    )
    for alias in ("beta", "gamma"):
        await _source(session, user_id=user_id, papers=(paper_id,), alias=alias)
    await _source(session, user_id=user_id, papers=(), alias="zeta")
    await session.commit()

    path = f"/v1/profiles/{paper_id}/library/sources"
    first = await client.get(path, params={"limit": 2})
    assert first.status_code == 200, first.text
    page = first.json()
    assert [item["name"] for item in page["items"]] == ["alpha", "beta"]
    item = page["items"][0]
    assert item == {
        "id": str(changed),
        "name": "alpha",
        "alias": "alpha",
        "in_paper": True,
        "desk": "News",
        "treatment": "always_feature",
        "muted": False,
        "kinds": [],
        "tags": ["morning"],
        "health": "unknown",
        "failing": False,
        "quiet": True,
        "changed": True,
    }
    assert page["total"] == 4
    assert page["summary"]["total"] == 4
    assert page["summary"]["in_paper"] == 3
    assert page["summary"]["changed"] == 1
    assert {"key": "News", "count": 1} in page["summary"]["by_desk"]
    assert page["next_name"] == "beta"
    assert page["next_id"] == page["items"][1]["id"]

    second = await client.get(
        path, params={"limit": 2, "after_name": page["next_name"], "after_id": page["next_id"]}
    )
    assert second.status_code == 200, second.text
    assert [row["name"] for row in second.json()["items"]] == ["gamma", "zeta"]
    assert second.json()["items"][1]["in_paper"] is False
    # A full page still offers the next key; only the empty page ends the walk.
    assert second.json()["next_name"] == "zeta"
    third = await client.get(
        path,
        params={
            "limit": 2,
            "after_name": second.json()["next_name"],
            "after_id": second.json()["next_id"],
        },
    )
    assert third.status_code == 200, third.text
    assert third.json()["items"] == []
    assert third.json()["next_name"] is None
    assert third.json()["next_id"] is None
    assert [
        row["name"] for row in (await client.get(path, params={"q": "GAM"})).json()["items"]
    ] == ["gamma"]
    assert [
        row["id"] for row in (await client.get(path, params={"desk": "News"})).json()["items"]
    ] == [str(changed)]
    assert (await client.get(path, params={"limit": 101})).status_code == 422


async def test_a_paper_change_round_trips_and_keeps_omitted_fields(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    paper_id = await _paper(session, user_id)
    source_id = await _source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()
    path = f"/v1/profiles/{paper_id}/sources/{source_id}"

    full = await client.put(path, json={"desk": "Culture", "treatment": "list_only", "muted": True})
    assert full.status_code == 200, full.text
    assert full.json() == {
        "source_id": str(source_id),
        "profile_id": str(paper_id),
        "alias": "alpha",
        "desk": "Culture",
        "treatment": "list_only",
        "muted": True,
    }

    one_field = await client.put(path, json={"desk": "Sports"})
    assert one_field.status_code == 200, one_field.text
    assert one_field.json()["treatment"] == "list_only"
    assert one_field.json()["muted"] is True
    assert await _link(session, user_id, paper_id, source_id) == {
        "desk": "Sports",
        "treatment": "list_only",
        "muted": True,
    }

    cleared = await client.put(path, json={"treatment": None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["desk"] == "Sports"
    assert cleared.json()["treatment"] is None
    assert cleared.json()["muted"] is True

    listed = await client.get(f"/v1/profiles/{paper_id}/library/sources", params={"q": "alpha"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"][0]["desk"] == "Sports"
    assert listed.json()["items"][0]["treatment"] is None
    assert listed.json()["items"][0]["muted"] is True


async def test_another_readers_paper_and_source_are_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await _reader(client, session)
    first_paper = await _paper(session, first)
    first_source = await _source(
        session, user_id=first, papers=(first_paper,), alias="alpha", desk="News"
    )
    await session.commit()

    client.cookies.clear()
    other = await _reader(client, session)
    own_paper = await _paper(session, other)
    await _source(session, user_id=other, papers=(own_paper,), alias="beta")
    await session.commit()

    count_before = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": other}
    )
    refused_add = await client.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.org/foreign.xml",
            "profile_id": str(first_paper),
            "verify": False,
        },
    )
    assert refused_add.status_code == 404, refused_add.text
    assert (
        await session.scalar(text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": other})
        == count_before
    )
    assert (await client.get(f"/v1/profiles/{first_paper}/library/sources")).status_code == 404
    assert (await client.get(f"/v1/profiles/{first_paper}/desks")).status_code == 404
    assert (
        await client.put(
            f"/v1/profiles/{first_paper}/desks", json={"desks": [{"desk_id": "unknown"}]}
        )
    ).status_code == 404
    assert (
        await client.put(
            f"/v1/profiles/{first_paper}/sources/{first_source}", json={"desk": "Stolen"}
        )
    ).status_code == 404
    assert (
        await client.delete(f"/v1/profiles/{first_paper}/sources/{first_source}")
    ).status_code == 404
    assert (await client.get(f"/v1/profiles/{first_paper}/memory")).status_code == 404
    assert (await client.delete(f"/v1/profiles/{first_paper}/memory")).status_code == 404

    # A source the reader cannot see is 404 even under their own paper, and writes nothing.
    foreign = f"/v1/profiles/{own_paper}/sources/{first_source}"
    assert (await client.put(foreign, json={"desk": "Stolen"})).status_code == 404
    assert (await client.delete(foreign)).status_code == 404
    assert await _link(session, first, first_paper, first_source) == {
        "desk": "News",
        "treatment": None,
        "muted": False,
    }
    assert await _link(session, other, own_paper, first_source) is None


async def test_an_invalid_treatment_is_400_and_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    paper_id = await _paper(session, user_id)
    source_id = await _source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()

    refused = await client.put(
        f"/v1/profiles/{paper_id}/sources/{source_id}", json={"treatment": "featured"}
    )

    assert refused.status_code == 400, refused.text
    assert await _link(session, user_id, paper_id, source_id) == {
        "desk": None,
        "treatment": None,
        "muted": False,
    }


async def test_removing_a_link_leaves_the_source_and_the_other_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    first_paper = await _paper(session, user_id)
    second_paper = await _paper(session, user_id)
    source_id = await _source(
        session, user_id=user_id, papers=(first_paper, second_paper), alias="shared"
    )
    await session.commit()
    path = f"/v1/profiles/{first_paper}/sources/{source_id}"
    assert (await client.put(path, json={"desk": "News", "muted": True})).status_code == 200

    removed = await client.delete(path)
    assert removed.status_code == 204
    assert await _link(session, user_id, first_paper, source_id) is None

    account = await session.execute(
        text("SELECT count(*) FROM sources WHERE id = :s"), {"s": source_id}
    )
    assert account.scalar_one() == 1
    first_list = await client.get(
        f"/v1/profiles/{first_paper}/library/sources",
        params={"q": "shared", "all_sources": True},
    )
    assert first_list.status_code == 200, first_list.text
    assert first_list.json()["items"][0]["in_paper"] is False
    second_list = await client.get(
        f"/v1/profiles/{second_paper}/library/sources", params={"q": "shared"}
    )
    assert second_list.status_code == 200, second_list.text
    assert second_list.json()["items"][0]["in_paper"] is True
    assert second_list.json()["items"][0]["desk"] is None

    still_writable = await client.put(
        f"/v1/profiles/{second_paper}/sources/{source_id}", json={"desk": "Local"}
    )
    assert still_writable.status_code == 200, still_writable.text
    assert await _link(session, user_id, second_paper, source_id) == {
        "desk": "Local",
        "treatment": None,
        "muted": False,
    }


async def test_forget_keeps_dismissals_and_counts_only_opens(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    paper_id = await _paper(session, user_id)
    source_id = await _source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    edition_id, items = await _composed(
        session, user_id=user_id, paper_id=paper_id, source_id=source_id
    )
    assert items
    assert (
        await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    ).status_code == 204
    assert (
        await client.put(f"/v1/editions/{edition_id}/reads/{items[0]}", json={"dismissed": True})
    ).status_code == 204

    before = (await client.get(f"/v1/profiles/{paper_id}/memory")).json()
    assert before["opened"] == 1
    assert (await client.delete(f"/v1/profiles/{paper_id}/memory")).status_code == 204

    after = (await client.get(f"/v1/profiles/{paper_id}/memory")).json()
    assert after["opened"] == 0
    kept = (
        await session.execute(
            text(
                "SELECT count(*) FROM item_reads"
                " WHERE user_id = :u AND edition_id = :e AND dismissed_at IS NOT NULL"
            ),
            {"u": user_id, "e": edition_id},
        )
    ).scalar_one()
    assert kept == 1


async def test_memory_counts_and_forget_are_scoped_to_this_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    first_paper = await _paper(session, user_id)
    second_paper = await _paper(session, user_id)
    source_id = await _source(
        session, user_id=user_id, papers=(first_paper, second_paper), alias="alpha"
    )
    first_edition, first_items = await _composed(
        session, user_id=user_id, paper_id=first_paper, source_id=source_id
    )
    second_edition, second_items = await _composed(
        session, user_id=user_id, paper_id=second_paper, source_id=source_id
    )
    assert first_items and second_items
    assert (
        await client.post(
            f"/v1/editions/{first_edition}/reads", json={"item_id": str(first_items[0])}
        )
    ).status_code == 204
    assert (
        await client.post(
            f"/v1/editions/{second_edition}/reads", json={"item_id": str(second_items[0])}
        )
    ).status_code == 204

    for paper_id, placed in ((first_paper, len(first_items)), (second_paper, len(second_items))):
        memory = await client.get(f"/v1/profiles/{paper_id}/memory")
        assert memory.status_code == 200, memory.text
        assert memory.json() == {"placed": placed, "opened": 1, "editions": 1}

    forget = await client.delete(f"/v1/profiles/{first_paper}/memory")
    assert forget.status_code == 204
    first_memory = await client.get(f"/v1/profiles/{first_paper}/memory")
    assert first_memory.status_code == 200, first_memory.text
    assert first_memory.json()["opened"] == 0
    second_memory = await client.get(f"/v1/profiles/{second_paper}/memory")
    assert second_memory.status_code == 200, second_memory.text
    assert second_memory.json() == {"placed": len(second_items), "opened": 1, "editions": 1}

    printed = await session.execute(
        text(
            "SELECT DISTINCT edition_id FROM edition_items WHERE user_id = :u ORDER BY edition_id"
        ),
        {"u": user_id},
    )
    assert sorted(row[0] for row in printed) == sorted([first_edition, second_edition])

    client.cookies.clear()
    other = await _reader(client, session)
    other_paper = await _paper(session, other)
    other_source = await _source(session, user_id=other, papers=(other_paper,), alias="alpha")
    other_edition, other_items = await _composed(
        session, user_id=other, paper_id=other_paper, source_id=other_source
    )
    assert (
        await client.post(
            f"/v1/editions/{other_edition}/reads", json={"item_id": str(other_items[0])}
        )
    ).status_code == 204
    untouched = await client.get(f"/v1/profiles/{other_paper}/memory")
    assert untouched.status_code == 200, untouched.text
    assert untouched.json() == {"placed": len(other_items), "opened": 1, "editions": 1}
    assert (await client.get(f"/v1/profiles/{first_paper}/memory")).status_code == 404


async def test_adding_and_removing_a_source_affects_only_the_selected_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The real add and remove routes respect the addressed paper, not the default."""
    user_id = await _reader(client, session)
    first = await _paper(session, user_id)
    second = await _paper(session, user_id)
    await session.commit()

    added = await client.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.org/isolated-feed.xml",
            "profile_id": str(second),
            "verify": False,
        },
    )
    assert added.status_code == 201, added.text
    source_id = uuid.UUID(added.json()["source_id"])
    assert added.json()["profile_id"] == str(second)
    assert await _link(session, user_id, first, source_id) is None
    assert await _link(session, user_id, second, source_id) is not None

    first_sources = await client.get(f"/v1/profiles/{first}/sources")
    second_sources = await client.get(f"/v1/profiles/{second}/sources")
    assert first_sources.status_code == second_sources.status_code == 200
    assert str(source_id) not in {source["id"] for source in first_sources.json()}
    assert str(source_id) in {source["id"] for source in second_sources.json()}

    assert (await client.delete(f"/v1/profiles/{second}/sources/{source_id}")).status_code == 204
    assert await _link(session, user_id, first, source_id) is None
    assert await _link(session, user_id, second, source_id) is None


async def _episodes(
    session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> list[tuple[str, bool]]:
    """(episode id, is_open) per follow episode of one paper+source, in order."""
    rows = await session.execute(
        text(
            "SELECT id, closed_at FROM follow_episodes"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
            " ORDER BY opened_at, id"
        ),
        {"u": user_id, "p": paper_id, "s": source_id},
    )
    return [(str(r[0]), r[1] is None) for r in rows]


async def test_follow_episodes_open_close_and_reopen_per_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice B2: link opens an episode, per-paper unlink closes only that
    paper's, retry opens none, refollow opens a new one, and account-wide
    archive (disablement) closes nothing."""
    user_id = await _reader(client, session)
    first = await _paper(session, user_id)
    second = await _paper(session, user_id)
    await session.commit()

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={
                "url": "https://example.org/episode-feed.xml",
                "profile_id": str(paper),
                "verify": False,
            },
        )

    added_first = await follow(first)
    assert added_first.status_code == 201, added_first.text
    source_id = uuid.UUID(added_first.json()["source_id"])
    assert (await follow(second)).status_code == 201
    first_eps = await _episodes(session, user_id, first, source_id)
    second_eps = await _episodes(session, user_id, second, source_id)
    assert [is_open for _, is_open in first_eps] == [True]
    assert [is_open for _, is_open in second_eps] == [True]

    # A retry of the same follow opens nothing.
    assert (await follow(first)).status_code == 201
    assert await _episodes(session, user_id, first, source_id) == first_eps

    # Unlink from the first paper closes only its episode.
    assert (await client.delete(f"/v1/profiles/{first}/sources/{source_id}")).status_code == 204
    first_after = await _episodes(session, user_id, first, source_id)
    assert [is_open for _, is_open in first_after] == [False]
    assert first_after[0][0] == first_eps[0][0]
    assert await _episodes(session, user_id, second, source_id) == second_eps

    # Refollow opens a new episode; the closed one is history, not rewritten.
    assert (await follow(first)).status_code == 201
    reopened = await _episodes(session, user_id, first, source_id)
    assert [is_open for _, is_open in reopened] == [False, True]
    assert reopened[0][0] == first_eps[0][0]
    assert reopened[1][0] != first_eps[0][0]

    # Account-wide archive is disablement, not unlink: episodes stay open.
    assert (await client.delete(f"/v1/sources/{source_id}")).status_code == 204
    assert [is_open for _, is_open in await _episodes(session, user_id, first, source_id)] == [
        False,
        True,
    ]
    assert await _episodes(session, user_id, second, source_id) == second_eps


async def test_existing_feed_is_a_new_follow_only_once_per_paper(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = await _reader(client, session)
    first = await _paper(session, user_id)
    second = await _paper(session, user_id)
    await session.commit()

    feed = {"url": "https://example.org/shared.xml", "verify": True}

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={**feed, "profile_id": str(paper)},
        )

    # A failed first-fetch check can archive the source for every paper.
    check = AsyncMock(return_value=True)
    monkeypatch.setattr("app.api.v1.sources.verify_new_source", check)
    original = await follow(first)
    assert original.status_code == 201, original.text
    assert original.json()["checked"] is True
    source_id = uuid.UUID(original.json()["source_id"])
    original_link = await _link(session, user_id, first, source_id)
    assert original_link is not None
    added = await follow(second)
    assert added.status_code == 201, added.text
    assert added.json()["checked"] is False
    assert added.json()["created"] is False
    assert added.json()["already_following"] is False
    assert added.json()["source_id"] == str(source_id)
    assert await _link(session, user_id, second, source_id) is not None
    repeated = await follow(second)
    assert repeated.json()["already_following"] is True
    assert repeated.json()["alias"] == added.json()["alias"]
    assert await _link(session, user_id, first, source_id) == original_link
    check.assert_awaited_once()


async def test_adding_existing_feed_to_second_paper_preserves_shared_health(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Brief A + ADR-0150 remaining effect: reusing an active source for a
    second paper must not reset its shared fetch health or failure count,
    and must not run another verification check."""
    user_id = await _reader(client, session)
    first = await _paper(session, user_id)
    second = await _paper(session, user_id)
    await session.commit()

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={
                "url": "https://example.org/shared-health.xml",
                "verify": True,
                "profile_id": str(paper),
            },
        )

    check = AsyncMock(return_value=True)
    monkeypatch.setattr("app.api.v1.sources.verify_new_source", check)
    original = await follow(first)
    assert original.status_code == 201, original.text
    source_id = uuid.UUID(original.json()["source_id"])

    repo = SourceRepository(session, user_id=user_id)
    await repo.record_outcome(source_id, ok=False)
    await repo.record_outcome(source_id, ok=False)
    await session.commit()
    before = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (before.health, before.consecutive_failures) == ("degraded", 2)

    added = await follow(second)
    assert added.status_code == 201, added.text
    assert added.json()["already_following"] is False
    assert added.json()["checked"] is False
    await session.commit()
    after = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (after.health, after.consecutive_failures) == ("degraded", 2)
    check.assert_awaited_once()

    repeated = await follow(second)
    assert repeated.json()["already_following"] is True
    await session.commit()
    retried = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (retried.health, retried.consecutive_failures) == ("degraded", 2)
    check.assert_awaited_once()


async def test_concurrent_identical_links_yield_one_row_and_stable_alias(
    session: AsyncSession, database: Database
) -> None:
    """Brief A race: identical adds in separate sessions insert one link;
    the loser gets the winner's alias with inserted=False, not an error."""
    import asyncio

    user_id = await make_user(session)
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.commit()

    async def link_once() -> tuple[str, bool]:
        async with database.session_factory() as s:
            result = await SourceRepository(s, user_id=user_id).link(
                profile_id=profile, source_id=source_id, alias="alpha"
            )
            await s.commit()
            return result

    (alias1, added1), (alias2, added2) = await asyncio.gather(link_once(), link_once())
    assert alias1 == alias2
    assert sorted([added1, added2]) == [False, True]
    count = await session.execute(
        text("SELECT count(*) FROM profile_sources WHERE profile_id = :p"), {"p": profile}
    )
    assert count.scalar_one() == 1


async def test_stale_archive_token_cannot_archive_a_restored_source(
    session: AsyncSession,
) -> None:
    """Brief A stale check: a verification holding the pre-restore token
    must not archive the source the reader has since restored."""
    user_id = await make_user(session)
    repo = SourceRepository(session, user_id=user_id)
    identity = {
        "plugin_id": "test",
        "name": "Token feed",
        "config": {"url": "https://example.org/token.xml"},
        "config_hash": f"token-{uuid.uuid4().hex}",
        "tags": [],
    }
    source_id, created, restored, stale_token = await repo.create_or_unarchive(**identity)
    assert (created, restored) == (True, False)
    await session.commit()

    await repo.archive(source_id)
    await session.commit()
    source_id2, created2, restored2, fresh_token = await repo.create_or_unarchive(**identity)
    assert source_id2 == source_id
    assert (created2, restored2) == (False, True)
    await session.commit()

    assert await repo.archive_if_unchanged(source_id, expected_updated_at=stale_token) is False
    await session.commit()
    assert (await repo.get(source_id)).archived is False

    assert await repo.archive_if_unchanged(source_id, expected_updated_at=fresh_token) is True
    await session.commit()
    assert (await repo.get(source_id)).archived is True


async def test_sections_report_sources_printed_in_this_papers_latest_edition(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await _reader(client, session)
    paper = await curated_paper(session, user_id=user_id)
    other = await _paper(session, user_id)
    await session.execute(
        text(
            "UPDATE sources SET name = 'Printed Publication' WHERE user_id = :u AND name = 'alpha'"
        ),
        {"u": user_id},
    )
    await session.commit()
    await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    response = await client.get(f"/v1/profiles/{paper}/desks")
    assert response.status_code == 200, response.text
    assert any("Printed Publication" in desk["recent_sources"] for desk in response.json()["desks"])
    untouched = await client.get(f"/v1/profiles/{other}/desks")
    assert untouched.status_code == 200, untouched.text
    assert all(not desk["recent_sources"] for desk in untouched.json()["desks"])


async def test_followed_topic_creates_a_desk_only_for_its_paper_and_composes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await _reader(client, session)
    paper = await curated_paper(session, user_id=user_id, items=0)
    other = await _paper(session, user_id)
    await session.commit()
    saved = await client.put(
        f"/v1/profiles/{paper}/desks",
        json={"desks": [{"desk_id": "anime", "position": 0}, {"desk_id": "news", "position": 1}]},
    )
    assert saved.status_code == 200, saved.text
    source = await session.scalar(
        text("SELECT id FROM sources WHERE user_id = :u AND name = 'alpha'"), {"u": user_id}
    )
    assert source is not None
    await session.execute(
        text(
            "UPDATE sources SET plugin_id = 'google_news', config = CAST(:c AS jsonb) "
            "WHERE id = :s AND user_id = :u"
        ),
        {"s": source, "u": user_id, "c": '{"feed":"search:archaeology"}'},
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id="archaeology-1",
        title="Archaeologists uncover a Roman harbour",
        url="https://example.org/archaeology",
        published_at=CURATED_NOW,
        payload={
            "title": "Archaeologists uncover a Roman harbour",
            "url": "https://example.org/archaeology",
            "summary": "A harbour emerged from the sand.",
            "topics": ["archaeology"],
        },
    )
    await session.commit()
    before = await client.get(f"/v1/profiles/{paper}/desks")
    untouched = await client.get(f"/v1/profiles/{other}/desks")
    assert before.status_code == untouched.status_code == 200
    assert "topic-archaeology" in {row["desk_id"] for row in before.json()["desks"]}
    assert "topic-archaeology" not in {row["desk_id"] for row in untouched.json()["desks"]}
    assert "world" not in {row["desk_id"] for row in before.json()["desks"]}
    edition = await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    plan = await session.scalar(
        text(
            "SELECT composer_plan FROM editions WHERE id = :e AND user_id = :u AND profile_id = :p"
        ),
        {"e": edition, "u": user_id, "p": paper},
    )
    desks = plan["editorial"]["desks"]
    assert any(row["desk_id"] == "topic-archaeology" and row["item_ids"] for row in desks)
    ids = [row["desk_id"] for row in desks]
    assert ids.index("anime") < ids.index("news") < ids.index("topic-archaeology")


async def test_listening_names_automatically_filed_source_from_its_last_edition(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await _reader(client, session)
    paper = await curated_paper(session, user_id=user_id)
    await session.execute(
        text("UPDATE sources SET name = 'Switched On Pop' WHERE user_id = :u AND name = 'alpha'"),
        {"u": user_id},
    )
    await session.commit()
    await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    response = await client.get(f"/v1/profiles/{paper}/desks")
    assert response.status_code == 200, response.text
    listening = next(desk for desk in response.json()["desks"] if desk["desk_id"] == "listening")
    assert "Switched On Pop" in listening["recent_sources"]


async def test_create_paper_route_and_list(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D3: POST /v1/profiles creates a real second paper; the list
    shows both oldest-first; the new paper starts empty."""
    await _reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    created = await client.post("/v1/profiles", json={"name": "  Second paper  "})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Second paper"
    assert body["id"] != default["id"]

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"], body["id"]]
    sources = await client.get(f"/v1/profiles/{body['id']}/sources")
    assert sources.status_code == 200
    assert sources.json() == []

    blank = await client.post("/v1/profiles", json={"name": "   "})
    assert blank.status_code == 422

    bad_layout = await client.post(
        "/v1/profiles",
        json={"name": "Bad layout", "layout": {"schema": 99, "name": "x", "sections": []}},
    )
    assert bad_layout.status_code == 422, bad_layout.text


async def test_a_new_paper_defaults_to_the_curated_engine(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Legacy-engine deletion step 1 (ADR-0088 amendment 09): a paper created
    through the API — the default-paper stand-in and an explicit create —
    starts on the curated engine, whatever the historical DB server_default
    still says (step 1b flips the column default and existing rows)."""
    user_id = await _reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    created = await client.post("/v1/profiles", json={"name": "Second paper"})
    assert created.status_code == 201, created.text

    rows = await session.execute(
        text("SELECT id, composer FROM profiles WHERE user_id = :u"), {"u": user_id}
    )
    composers = {str(row["id"]): row["composer"] for row in rows.mappings()}
    assert composers[default["id"]] == "curated"
    assert composers[created.json()["id"]] == "curated"


async def test_create_paper_rejects_a_nul_byte_in_the_name(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A NUL in the name is schema-valid (1-80 chars) but Postgres text
    cannot store it: creation must answer the coded 422, never the psycopg
    500 the fuzz found (seed 777), and must store nothing."""
    await _reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    for name in ("\x00", "a\x00b", "ab\x00", " \x00 "):
        refused = await client.post("/v1/profiles", json={"name": name})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_paper_name"

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"]]

    created = await client.post("/v1/profiles", json={"name": "Fine paper"})
    assert created.status_code == 201, created.text


async def test_create_paper_rejects_a_nul_byte_in_the_layout(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The layout is stored as jsonb, which likewise refuses NUL strings:
    an otherwise-valid layout carrying one answers 422 `invalid_layout`
    naming the field, not a 500 on insert, and stores nothing."""
    import copy

    from app.core.papers import layout_preset

    await _reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    layout = copy.deepcopy(layout_preset("front_page"))
    layout["sections"][0]["title"] = "Bad \x00 title"
    refused = await client.post("/v1/profiles", json={"name": "Nul layout", "layout": layout})
    assert refused.status_code == 422, refused.text
    body = refused.json()
    assert body["code"] == "invalid_layout"
    assert {"field": "sections[0].title", "code": "bad_value"} in body["errors"]

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"]]


async def test_create_paper_limit_is_enforced_by_the_service(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The max_profiles_per_user knob: at the limit, creation refuses with
    a coded 422 instead of minting paper n+1."""
    from app.services.papers import PaperCreateError, create_paper, get_or_create_default

    user_id = await _reader(client, session)
    await get_or_create_default(session, user_id=user_id)
    await session.commit()
    try:
        await create_paper(session, user_id=user_id, name="One too many", max_papers=1)
        raise AssertionError("second paper accepted past the limit")
    except PaperCreateError as error:
        assert error.code == "paper_limit"
        assert error.http_status == 422
