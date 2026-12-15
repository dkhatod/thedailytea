"""Onboarding creates a user-owned starter paper and queues its first edition.

Marked slow because the route exercises Postgres scoping, transaction writes,
unique source reuse, and the job queue.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow

EXPECTED_FEEDS = {
    "https://platformer.news/feed",
    "https://theankler.substack.com/feed",
    "https://switchedonpop.substack.com/feed",
    "https://www.blackbirdspyplane.com/feed",
    "https://newsletter.doomberg.com/feed",
    "https://velvetnoise.substack.com/feed",
}

# Snapshot of the starter gallery onboarding follows: the six publication
# feeds above plus `CONFIGURED_DEFAULTS`. It is pinned by name (not derived
# from the catalog modules) so a gallery edit is a deliberate, visible diff
# here. The set shrank 19 -> 14 when Max Fosh and the archaeology, climate,
# games and wildlife news topics were removed and fern was swapped for
# NEVER TOO SMALL (981fb02c); these tests still expected the old gallery.
EXPECTED_STARTER_NAMES = frozenset(
    {
        "Platformer",
        "The Ankler",
        "Switched On Pop",
        "Blackbird Spyplane",
        "Doomberg",
        "Velvet Noise by Maja",
        "EthosLab",
        "Super Eyepatch Wolf",
        "Michael Reeves",
        "Optimum",
        "NEVER TOO SMALL",
        "Space exploration",
        "The Verge",
        "Smitten Kitchen",
    }
)


async def test_skip_onboarding_retries_reuse_first_paper_and_active_job(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)

    first = await api.post("/v1/onboarding", json={"skip_setup": True})
    profile_id = first.json()["profile_id"]
    await session.execute(
        text("UPDATE profiles SET schedule = CAST(:schedule AS jsonb) WHERE id = :p"),
        {
            "schedule": '{"schema":1,"days":[1,2,3,4,5],"time":"09:30","timezone":"UTC"}',
            "p": profile_id,
        },
    )
    await session.commit()
    retry = await api.post("/v1/onboarding", json={"skip_setup": True})

    assert first.status_code == 202, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json() == first.json()
    saved = await session.scalar(
        text("SELECT schedule FROM profiles WHERE id = :p"), {"p": profile_id}
    )
    assert saved["time"] == "09:30"


async def test_skip_onboarding_requires_authentication(api: httpx.AsyncClient) -> None:
    response = await api.post("/v1/onboarding", json={"skip_setup": True})
    assert response.status_code == 401


async def test_catalog_shows_the_approved_starter_sources(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.get("/v1/onboarding/catalog")

    assert response.status_code == 200, response.text
    catalog = response.json()
    assert {source["feed_url"] for source in catalog} >= EXPECTED_FEEDS
    assert {source["plugin_id"] for source in catalog} >= {
        "substack",
        "youtube",
        "google_news",
        "web_recipe",
    }
    assert any(source["name"] == "Velvet Noise by Maja" for source in catalog)
    assert {source["genre"] for source in catalog} >= {"music"}
    assert not any("politic" in source["genre"].lower() for source in catalog)


async def test_each_user_gets_separate_starter_paper_and_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    first_user = await sign_up(api, users)
    first = (await api.post("/v1/onboarding", json={"skip_setup": True})).json()
    first_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": first_user}
    )
    first_source_ids = set(first_sources.scalars())

    api.cookies.clear()
    second_user = await sign_up(api, users)
    second = (await api.post("/v1/onboarding", json={"skip_setup": True})).json()
    second_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": second_user}
    )

    assert first["profile_id"] != second["profile_id"]
    assert first_source_ids.isdisjoint(set(second_sources.scalars()))


async def test_onboarding_rejects_unapproved_catalog_override(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.post(
        "/v1/onboarding", json={"skip_setup": True, "sources": ["politics.example"]}
    )
    assert response.status_code == 422


async def _source_names(api: httpx.AsyncClient, profile_id: str) -> list[str]:
    return [s["name"] for s in (await api.get(f"/v1/profiles/{profile_id}/sources")).json()]


def _by_name(sources: list[dict], name: str) -> dict:
    """Find a listed source by name, failing with the names that are present.

    A bare ``next(...)`` on a gallery name raises StopIteration (surfaced as
    "coroutine raised StopIteration" inside a test), which hides that the
    gallery changed; this names the missing entry and what replaced it.
    """
    for source in sources:
        if source["name"] == name:
            return source
    raise AssertionError(f"no source named {name!r}; present: {sorted(s['name'] for s in sources)}")


async def test_setup_opens_on_the_default_paper_with_the_starters_already_followed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)

    r = await api.get("/v1/onboarding/paper")
    assert r.status_code == 200, r.text
    profile_id = r.json()["profile_id"]
    names = await _source_names(api, profile_id)
    assert set(names) == EXPECTED_STARTER_NAMES
    assert len(names) == len(EXPECTED_STARTER_NAMES)

    # Opening it builds nothing: no job, and the user is not onboarded yet.
    jobs = await session.execute(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    assert jobs.scalar_one() == 0
    onboarded = await session.execute(
        text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded.scalar_one() is None

    # Again: the same paper, the same defaults.
    again = await api.get("/v1/onboarding/paper")
    assert again.json()["profile_id"] == profile_id
    names = await _source_names(api, profile_id)
    assert set(names) == EXPECTED_STARTER_NAMES
    assert len(names) == len(EXPECTED_STARTER_NAMES)


async def test_a_starter_removed_during_setup_stays_removed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    listed = (await api.get(f"/v1/profiles/{profile_id}/sources")).json()
    doomed = _by_name(listed, "Doomberg")
    assert (await api.delete(f"/v1/sources/{doomed['id']}")).status_code == 204

    # Coming back to setup, or building the paper, does not bring it back.
    assert (await api.get("/v1/onboarding/paper")).status_code == 200
    assert "Doomberg" not in await _source_names(api, profile_id)

    built = await api.post("/v1/onboarding", json={"skip_setup": True})
    assert built.status_code == 202, built.text
    assert built.json()["profile_id"] == profile_id
    names = await _source_names(api, profile_id)
    assert set(names) == EXPECTED_STARTER_NAMES - {"Doomberg"}
    assert len(names) == len(EXPECTED_STARTER_NAMES) - 1
    onboarded = await session.execute(
        text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded.scalar_one() is not None


async def test_a_source_added_during_setup_is_in_the_paper_that_gets_built(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    added = await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    assert added.status_code == 201, added.text

    await api.post("/v1/onboarding", json={"skip_setup": True})
    names = await _source_names(api, profile_id)
    assert set(names) == EXPECTED_STARTER_NAMES | {"hnrss"}
    assert len(names) == len(EXPECTED_STARTER_NAMES) + 1


async def test_setup_paper_requires_authentication(api: httpx.AsyncClient) -> None:
    assert (await api.get("/v1/onboarding/paper")).status_code == 401


async def test_selection_only_unlinks_unchecked_from_first_paper(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    listed = (await api.get(f"/v1/profiles/{profile_id}/sources")).json()
    shown = [source["id"] for source in listed]
    kept, removed = shown[0], shown[1]
    other_profile = await session.scalar(
        text(
            "INSERT INTO profiles (user_id, name, layout, schedule, next_compose_at, composer)"
            " SELECT user_id, 'Another paper', layout, schedule, next_compose_at, 'curated'"
            " FROM profiles WHERE id = :p AND user_id = :u RETURNING id"
        ),
        {"p": profile_id, "u": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO profile_sources (user_id, profile_id, source_id, alias, priority, muted)"
            " SELECT user_id, :other, source_id, alias, priority, muted FROM profile_sources"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :source"
        ),
        {"other": other_profile, "u": user_id, "p": profile_id, "source": removed},
    )
    await session.commit()
    response = await api.post(
        "/v1/onboarding",
        json={
            "skip_setup": True,
            "selection": {"shown": shown, "selected": [kept]},
        },
    )
    assert response.status_code == 202, response.text
    remaining = (await api.get(f"/v1/profiles/{profile_id}/sources")).json()
    assert [source["id"] for source in remaining] == [kept]
    archived = await session.scalar(
        text("SELECT archived_at IS NOT NULL FROM sources WHERE user_id = :u AND id = :id"),
        {"u": user_id, "id": removed},
    )
    assert archived is False
    other_sources = (await api.get(f"/v1/profiles/{other_profile}/sources")).json()
    assert [source["id"] for source in other_sources] == [removed]
    # Retrying the same form after success leaves the paper unchanged.
    retry = await api.post(
        "/v1/onboarding",
        json={
            "skip_setup": True,
            "selection": {"shown": shown, "selected": [kept]},
        },
    )
    assert retry.status_code == 200, retry.text
    assert [
        source["id"] for source in (await api.get(f"/v1/profiles/{profile_id}/sources")).json()
    ] == [kept]


async def test_selection_rejects_unknown_source_without_partial_changes(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    from uuid import uuid4

    await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    shown = [s["id"] for s in (await api.get(f"/v1/profiles/{profile_id}/sources")).json()]
    result = await api.post(
        "/v1/onboarding",
        json={"skip_setup": True, "selection": {"shown": [*shown, str(uuid4())], "selected": []}},
    )
    assert result.status_code == 404, result.text
    after = [s["id"] for s in (await api.get(f"/v1/profiles/{profile_id}/sources")).json()]
    assert after == shown


async def test_existing_onboarding_paper_gets_mixed_defaults_without_restoring_removals(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    old = await api.post(
        "/v1/sources/substack", json={"handle_or_url": "https://platformer.news", "verify": False}
    )
    assert old.status_code == 201, old.text
    paper = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert {source["plugin_id"] for source in sources} >= {
        "substack",
        "youtube",
        "google_news",
        "web_recipe",
        "rss",
    }
    chosen = _by_name(sources, "EthosLab")
    preserved = _by_name(sources, "NEVER TOO SMALL")
    await session.execute(
        text(
            "UPDATE source_state SET consecutive_failures = 2 WHERE source_id IN "
            "(SELECT id FROM sources WHERE id = :id AND user_id = :user_id)"
        ),
        {"id": preserved["id"], "user_id": user_id},
    )
    await session.commit()
    assert (await api.delete(f"/v1/sources/{chosen['id']}")).status_code == 204
    assert (await api.get("/v1/onboarding/paper")).status_code == 200
    again = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert "EthosLab" not in {source["name"] for source in again}
    assert len(again) == len(sources) - 1
    failures = await session.scalar(
        text(
            "SELECT consecutive_failures FROM source_state WHERE source_id IN "
            "(SELECT id FROM sources WHERE id = :id AND user_id = :user_id)"
        ),
        {"id": preserved["id"], "user_id": user_id},
    )
    assert failures == 2
