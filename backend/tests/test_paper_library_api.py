"""The Library listing, one source link, and Memory.

`GET /v1/papers/{id}/library/sources` (choices, summary, keyset walk),
`PUT|DELETE|POST /v1/papers/{id}/sources/{source_id}` (desk, treatment, mute, follow/restore) and
`GET|DELETE /v1/papers/{id}/memory`.

**Written before the implementation** (TDD). Real Postgres, real routes, real
sessions. Every case names the scope it falsifies: two readers, two papers of
one reader, and the account source that survives a paper's removal.

The rest of paper settings lives with its own route family:
`test_paper_sources_api.py` (adding, following, archiving a source),
`test_paper_desks_api.py` (the desks a paper shows), and `test_papers_api.py`
(creating and listing papers).
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import compose_once, make_paper, make_source, read_link, reader

pytestmark = pytest.mark.slow


async def test_library_page_maps_paper_choices_summary_and_keyset(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    changed = await make_source(
        session,
        user_id=user_id,
        papers=(paper_id,),
        alias="alpha",
        tags=("morning",),
        desk="News",
        treatment="always_feature",
    )
    for alias in ("beta", "gamma"):
        await make_source(session, user_id=user_id, papers=(paper_id,), alias=alias)
    await make_source(session, user_id=user_id, papers=(), alias="zeta")
    await session.commit()

    path = f"/v1/papers/{paper_id}/library/sources"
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
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()
    path = f"/v1/papers/{paper_id}/sources/{source_id}"

    full = await client.put(path, json={"desk": "Culture", "treatment": "list_only", "muted": True})
    assert full.status_code == 200, full.text
    assert full.json() == {
        "source_id": str(source_id),
        "paper_id": str(paper_id),
        "alias": "alpha",
        "desk": "Culture",
        "treatment": "list_only",
        "muted": True,
    }

    one_field = await client.put(path, json={"desk": "Sports"})
    assert one_field.status_code == 200, one_field.text
    assert one_field.json()["treatment"] == "list_only"
    assert one_field.json()["muted"] is True
    assert await read_link(session, user_id, paper_id, source_id) == {
        "desk": "Sports",
        "treatment": "list_only",
        "muted": True,
    }

    cleared = await client.put(path, json={"treatment": None})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["desk"] == "Sports"
    assert cleared.json()["treatment"] is None
    assert cleared.json()["muted"] is True

    listed = await client.get(f"/v1/papers/{paper_id}/library/sources", params={"q": "alpha"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"][0]["desk"] == "Sports"
    assert listed.json()["items"][0]["treatment"] is None
    assert listed.json()["items"][0]["muted"] is True


async def test_another_readers_paper_and_source_are_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await reader(client, session)
    first_paper = await make_paper(session, first)
    first_source = await make_source(
        session, user_id=first, papers=(first_paper,), alias="alpha", desk="News"
    )
    await session.commit()

    client.cookies.clear()
    other = await reader(client, session)
    own_paper = await make_paper(session, other)
    await make_source(session, user_id=other, papers=(own_paper,), alias="beta")
    await session.commit()

    count_before = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": other}
    )
    refused_add = await client.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.org/foreign.xml",
            "paper_id": str(first_paper),
            "verify": False,
        },
    )
    assert refused_add.status_code == 404, refused_add.text
    assert (
        await session.scalar(text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": other})
        == count_before
    )
    assert (await client.get(f"/v1/papers/{first_paper}/library/sources")).status_code == 404
    assert (await client.get(f"/v1/papers/{first_paper}/desks")).status_code == 404
    assert (
        await client.put(
            f"/v1/papers/{first_paper}/desks", json={"desks": [{"desk_id": "unknown"}]}
        )
    ).status_code == 404
    assert (
        await client.put(
            f"/v1/papers/{first_paper}/sources/{first_source}", json={"desk": "Stolen"}
        )
    ).status_code == 404
    assert (
        await client.delete(f"/v1/papers/{first_paper}/sources/{first_source}")
    ).status_code == 404
    assert (await client.get(f"/v1/papers/{first_paper}/memory")).status_code == 404
    assert (await client.delete(f"/v1/papers/{first_paper}/memory")).status_code == 404

    # A source the reader cannot see is 404 even under their own paper, and writes nothing.
    foreign = f"/v1/papers/{own_paper}/sources/{first_source}"
    assert (await client.put(foreign, json={"desk": "Stolen"})).status_code == 404
    assert (await client.delete(foreign)).status_code == 404
    assert await read_link(session, first, first_paper, first_source) == {
        "desk": "News",
        "treatment": None,
        "muted": False,
    }
    assert await read_link(session, other, own_paper, first_source) is None


async def test_an_invalid_treatment_is_400_and_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()

    refused = await client.put(
        f"/v1/papers/{paper_id}/sources/{source_id}", json={"treatment": "featured"}
    )

    assert refused.status_code == 400, refused.text
    assert await read_link(session, user_id, paper_id, source_id) == {
        "desk": None,
        "treatment": None,
        "muted": False,
    }


async def test_removing_a_link_leaves_the_source_and_the_other_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    first_paper = await make_paper(session, user_id)
    second_paper = await make_paper(session, user_id)
    source_id = await make_source(
        session, user_id=user_id, papers=(first_paper, second_paper), alias="shared"
    )
    await session.commit()
    path = f"/v1/papers/{first_paper}/sources/{source_id}"
    assert (await client.put(path, json={"desk": "News", "muted": True})).status_code == 200

    removed = await client.delete(path)
    assert removed.status_code == 204
    assert await read_link(session, user_id, first_paper, source_id) is None

    account = await session.execute(
        text("SELECT count(*) FROM sources WHERE id = :s"), {"s": source_id}
    )
    assert account.scalar_one() == 1
    first_list = await client.get(
        f"/v1/papers/{first_paper}/library/sources",
        params={"q": "shared", "all_sources": True},
    )
    assert first_list.status_code == 200, first_list.text
    assert first_list.json()["items"][0]["in_paper"] is False
    second_list = await client.get(
        f"/v1/papers/{second_paper}/library/sources", params={"q": "shared"}
    )
    assert second_list.status_code == 200, second_list.text
    assert second_list.json()["items"][0]["in_paper"] is True
    assert second_list.json()["items"][0]["desk"] is None

    still_writable = await client.put(
        f"/v1/papers/{second_paper}/sources/{source_id}", json={"desk": "Local"}
    )
    assert still_writable.status_code == 200, still_writable.text
    assert await read_link(session, user_id, second_paper, source_id) == {
        "desk": "Local",
        "treatment": None,
        "muted": False,
    }


async def test_a_removed_link_is_restored_only_through_the_follow_route(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()
    path = f"/v1/papers/{paper_id}/sources/{source_id}"
    chosen = await client.put(
        path, json={"desk": "Culture", "treatment": "list_only", "muted": True}
    )
    assert chosen.status_code == 200, chosen.text

    assert (await client.delete(path)).status_code == 204
    assert await read_link(session, user_id, paper_id, source_id) is None
    stale_put = await client.put(path, json={"desk": "Culture"})
    assert stale_put.status_code == 404, stale_put.text

    restored = await client.post(
        path,
        params={"alias": "alpha"},
        json={"desk": "Culture", "treatment": "list_only", "muted": True},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json() == {
        "source_id": str(source_id),
        "paper_id": str(paper_id),
        "alias": "alpha",
        "desk": "Culture",
        "treatment": "list_only",
        "muted": True,
    }
    assert await read_link(session, user_id, paper_id, source_id) == {
        "desk": "Culture",
        "treatment": "list_only",
        "muted": True,
    }
    listed = await client.get(f"/v1/papers/{paper_id}/library/sources", params={"q": "alpha"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["items"][0]["in_paper"] is True
    assert listed.json()["items"][0]["desk"] == "Culture"
    assert listed.json()["items"][0]["treatment"] == "list_only"
    assert listed.json()["items"][0]["muted"] is True


async def test_restoring_a_link_is_scoped_and_refuses_archived_sources(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await reader(client, session)
    first_paper = await make_paper(session, first)
    first_source = await make_source(session, user_id=first, papers=(first_paper,), alias="alpha")
    await session.commit()

    client.cookies.clear()
    other = await reader(client, session)
    own_paper = await make_paper(session, other)
    own_source = await make_source(session, user_id=other, papers=(own_paper,), alias="beta")
    await session.commit()

    foreign_paper = await client.post(f"/v1/papers/{first_paper}/sources/{first_source}", json={})
    assert foreign_paper.status_code == 404, foreign_paper.text
    foreign_source = await client.post(f"/v1/papers/{own_paper}/sources/{first_source}", json={})
    assert foreign_source.status_code == 404, foreign_source.text
    assert await read_link(session, first, first_paper, first_source) is not None
    assert await read_link(session, other, own_paper, first_source) is None

    own_path = f"/v1/papers/{own_paper}/sources/{own_source}"
    assert (await client.delete(own_path)).status_code == 204
    invalid = await client.post(own_path, json={"treatment": "featured"})
    assert invalid.status_code == 400, invalid.text
    assert await read_link(session, other, own_paper, own_source) is None
    assert (
        await client.post(f"/v1/papers/{own_paper}/sources/{first_source}", json={})
    ).status_code == 404


async def test_restoring_refuses_an_archived_account_source(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    await session.commit()
    path = f"/v1/papers/{paper_id}/sources/{source_id}"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(f"/v1/sources/{source_id}")).status_code == 204

    refused = await client.post(path, params={"alias": "alpha"}, json={})
    assert refused.status_code == 404, refused.text
    assert await read_link(session, user_id, paper_id, source_id) is None


async def test_forget_keeps_dismissals_and_counts_only_opens(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper_id,), alias="alpha")
    edition_id, items = await compose_once(
        session, user_id=user_id, paper_id=paper_id, source_id=source_id
    )
    assert items
    assert (
        await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    ).status_code == 204
    assert (
        await client.put(f"/v1/editions/{edition_id}/reads/{items[0]}", json={"dismissed": True})
    ).status_code == 204

    before = (await client.get(f"/v1/papers/{paper_id}/memory")).json()
    assert before["opened"] == 1
    assert (await client.delete(f"/v1/papers/{paper_id}/memory")).status_code == 204

    after = (await client.get(f"/v1/papers/{paper_id}/memory")).json()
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
    user_id = await reader(client, session)
    first_paper = await make_paper(session, user_id)
    second_paper = await make_paper(session, user_id)
    source_id = await make_source(
        session, user_id=user_id, papers=(first_paper, second_paper), alias="alpha"
    )
    first_edition, first_items = await compose_once(
        session, user_id=user_id, paper_id=first_paper, source_id=source_id
    )
    second_edition, second_items = await compose_once(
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
        memory = await client.get(f"/v1/papers/{paper_id}/memory")
        assert memory.status_code == 200, memory.text
        assert memory.json() == {"placed": placed, "opened": 1, "editions": 1}

    forget = await client.delete(f"/v1/papers/{first_paper}/memory")
    assert forget.status_code == 204
    first_memory = await client.get(f"/v1/papers/{first_paper}/memory")
    assert first_memory.status_code == 200, first_memory.text
    assert first_memory.json()["opened"] == 0
    second_memory = await client.get(f"/v1/papers/{second_paper}/memory")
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
    other = await reader(client, session)
    other_paper = await make_paper(session, other)
    other_source = await make_source(session, user_id=other, papers=(other_paper,), alias="alpha")
    other_edition, other_items = await compose_once(
        session, user_id=other, paper_id=other_paper, source_id=other_source
    )
    assert (
        await client.post(
            f"/v1/editions/{other_edition}/reads", json={"item_id": str(other_items[0])}
        )
    ).status_code == 204
    untouched = await client.get(f"/v1/papers/{other_paper}/memory")
    assert untouched.status_code == 200, untouched.text
    assert untouched.json() == {"placed": len(other_items), "opened": 1, "editions": 1}
    assert (await client.get(f"/v1/papers/{first_paper}/memory")).status_code == 404
