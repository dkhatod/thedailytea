"""Source channels: the reader names tags and assigns them (TASK-DK0102).

A section routes by tag, so tags are the only thing that lets a paper with
thousands of sources stay routable. This is the write path: replace one
source's channels, and assign one channel to many sources in one request.

**Written before the implementation.** Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import uuid

import httpx2 as httpx
import pytest

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _paper(api: httpx.AsyncClient, users: list[str], *handles: str) -> tuple[str, list[str]]:
    """A signed-in user who follows `handles`; returns (paper id, source ids)."""
    await sign_up(api, users)
    ids: list[str] = []
    for handle in handles:
        r = await api.post("/v1/sources/substack", json={"handle_or_url": handle})
        assert r.status_code == 201, r.text
        ids.append(r.json()["source_id"])
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return paper, ids


async def _channels(api: httpx.AsyncClient, paper: str) -> dict[str, list[str]]:
    """The reader's channels per source. `tags` also holds the paper's markers."""
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    return {s["id"]: s["channels"] for s in sources}


# --- One source -------------------------------------------------------------------


async def test_set_tags_replaces_a_sources_channels(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper, (source_id,) = await _paper(api, users, "demo")

    r = await api.put(f"/v1/sources/{source_id}/tags", json={"tags": ["Tech", "Local"]})
    assert r.status_code == 200, r.text
    assert r.json() == {"source_id": source_id, "channels": ["Tech", "Local"]}
    assert (await _channels(api, paper))[source_id] == ["Tech", "Local"]

    # A set replaces: the second call does not merge with the first.
    r = await api.put(f"/v1/sources/{source_id}/tags", json={"tags": []})
    assert r.json()["channels"] == []
    assert (await _channels(api, paper))[source_id] == []


async def test_channels_are_trimmed_and_a_case_repeat_is_dropped(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    _, (source_id,) = await _paper(api, users, "demo")
    r = await api.put(
        f"/v1/sources/{source_id}/tags",
        json={"tags": ["  Tech  ", "tech", "TECH", "", "   ", "Local"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["channels"] == ["Tech", "Local"]


@pytest.mark.parametrize(
    ("tags", "code"),
    [
        (["x" * 41], "invalid_channel"),
        ([f"channel-{n}" for n in range(13)], "too_many_channels"),
    ],
)
async def test_a_channel_the_paper_refuses_is_422(
    api: httpx.AsyncClient, users: list[str], tags: list[str], code: str
) -> None:
    _, (source_id,) = await _paper(api, users, "demo")
    r = await api.put(f"/v1/sources/{source_id}/tags", json={"tags": tags})
    assert r.status_code == 422, r.text
    assert r.json()["code"] == code


async def test_a_tag_write_needs_a_session(api: httpx.AsyncClient) -> None:
    r = await api.put(f"/v1/sources/{uuid.uuid4()}/tags", json={"tags": ["Tech"]})
    assert r.status_code in (401, 403)


async def test_a_nonexistent_source_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    r = await api.put(f"/v1/sources/{uuid.uuid4()}/tags", json={"tags": ["Tech"]})
    assert r.status_code == 404


async def test_another_users_source_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    _, (source_id,) = await _paper(api, users, "demo")
    api.cookies.clear()
    await sign_up(api, users)
    r = await api.put(f"/v1/sources/{source_id}/tags", json={"tags": ["Tech"]})
    assert r.status_code == 404


# --- Many sources -----------------------------------------------------------------


async def test_bulk_assign_adds_one_channel_to_many_sources(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper, source_ids = await _paper(api, users, "demo", "demo2", "demo3")

    r = await api.put(
        "/v1/sources/tags",
        json={"source_ids": source_ids[:2], "add": ["Tech"], "remove": []},
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"updated": 2}

    tags = await _channels(api, paper)
    # Each Substack still carries its seeded kind; the bulk edit adds to it.
    assert tags[source_ids[0]] == ["article", "Tech"]
    assert tags[source_ids[1]] == ["article", "Tech"]
    # Untouched, so it still has only what it arrived with. `substack` is the
    # paper's own marker and is not in this list; the kind is the reader's to keep.
    assert tags[source_ids[2]] == ["article"]


async def test_bulk_assign_keeps_what_a_source_already_had(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper, (source_id,) = await _paper(api, users, "demo")
    await api.put(f"/v1/sources/{source_id}/tags", json={"tags": ["Local"]})

    r = await api.put("/v1/sources/tags", json={"source_ids": [source_id], "add": ["Tech"]})
    assert r.status_code == 200, r.text
    assert (await _channels(api, paper))[source_id] == ["Local", "Tech"]


async def test_bulk_remove_returns_sources_to_unrouted(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper, (source_id,) = await _paper(api, users, "demo")
    await api.put(f"/v1/sources/{source_id}/tags", json={"tags": ["Local", "Tech"]})

    r = await api.put("/v1/sources/tags", json={"source_ids": [source_id], "remove": ["tech"]})
    assert r.status_code == 200, r.text
    assert (await _channels(api, paper))[source_id] == ["Local"]


async def test_a_bulk_assign_with_another_users_source_changes_nothing(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    _paper_id, (source_id,) = await _paper(api, users, "demo")
    api.cookies.clear()
    await sign_up(api, users)

    r = await api.put("/v1/sources/tags", json={"source_ids": [source_id], "add": ["Tech"]})
    assert r.status_code == 404


async def test_a_bulk_assign_of_nothing_is_422(api: httpx.AsyncClient, users: list[str]) -> None:
    await _paper(api, users, "demo")
    r = await api.put("/v1/sources/tags", json={"source_ids": [], "add": ["Tech"]})
    assert r.status_code == 422
