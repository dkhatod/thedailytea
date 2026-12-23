"""Scoped, paginated search for the paper settings picker (docs/product-architecture.md)."""

from __future__ import annotations

import time
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def test_search_is_paged_and_keeps_queries_separate(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    for handle in ("demo", "demo2", "demo3"):
        response = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": handle})
        assert response.status_code == 201, response.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    path = f"/v1/profiles/{paper}/settings/sources"
    first = await api.get(path, params={"limit": 1})
    assert first.status_code == 200, first.text
    assert len(first.json()["items"]) == 1
    cursor = first.json()["next_cursor"]
    assert cursor
    second = await api.get(path, params={"limit": 1, "cursor": cursor})
    assert second.status_code == 200, second.text
    assert second.json()["items"][0]["id"] != first.json()["items"][0]["id"]
    assert (await api.get(path, params={"q": "other", "cursor": cursor})).status_code == 422
    assert (await api.get(path, params={"q": "%"})).json()["items"] == []
    assert (await api.get(path, params={"q": "_"})).json()["items"] == []
    assert (await api.get(path, params={"cursor": "not-a-cursor"})).status_code == 422
    assert (await api.get(path, params={"limit": 101})).status_code == 422
    api.cookies.clear()
    await sign_up(api, users)
    assert (await api.get(path)).status_code == 404


async def test_tag_search_deduplicates_case_and_is_scoped(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    for handle, tag in (("demo", "Tech"), ("demo2", "tech")):
        response = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": handle})
        assert response.status_code == 201, response.text
        source_id = response.json()["source_id"]
        assert (
            await api.put(f"/v1/sources/{source_id}/tags", json={"tags": [tag]})
        ).status_code == 200
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    path = f"/v1/profiles/{paper}/settings/tags"
    response = await api.get(path, params={"q": "tec"})
    assert response.status_code == 200, response.text
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0].casefold() == "tech"
    assert (await api.get(path, params={"q": "substack"})).json()["items"] == []
    assert (await api.get(path, params={"cursor": "garbage"})).status_code == 422
    api.cookies.clear()
    await sign_up(api, users)
    assert (await api.get(path)).status_code == 404


async def test_unicode_tag_matching_follows_composer_casefold(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": "demo"})
    assert response.status_code == 201
    source_id = response.json()["source_id"]
    assert (
        await api.put(f"/v1/sources/{source_id}/tags", json={"tags": ["Straße", "Tech"]})
    ).status_code == 200
    second = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": "demo2"})
    assert (
        await api.put(f"/v1/sources/{second.json()['source_id']}/tags", json={"tags": ["STRASSE"]})
    ).status_code == 200
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    tag_page = await api.get(f"/v1/profiles/{paper}/settings/tags")
    assert tag_page.status_code == 200
    assert len([tag for tag in tag_page.json()["items"] if tag.casefold() == "strasse"]) == 1
    first_page = await api.get(f"/v1/profiles/{paper}/settings/tags", params={"limit": 1})
    assert len(first_page.json()["items"]) == 1
    cursor = first_page.json()["next_cursor"]
    assert cursor
    second_page = await api.get(
        f"/v1/profiles/{paper}/settings/tags", params={"limit": 1, "cursor": cursor}
    )
    assert second_page.json()["items"] == ["Tech"]
    assert second_page.json()["next_cursor"] is None
    response = await api.post(
        f"/v1/profiles/{paper}/settings/coverage",
        json={"sections": [{"key": "news", "aliases": [], "tags": ["STRASSE"]}]},
    )
    assert response.status_code == 200
    assert response.json()["routed"] == 2


async def test_lookup_resolves_only_paper_aliases_and_leaves_missing_out(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": "demo"})
    assert response.status_code == 201
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    source = (await api.get(f"/v1/profiles/{paper}/settings/sources")).json()["items"][0]
    path = f"/v1/profiles/{paper}/settings/sources/lookup"
    response = await api.post(path, json={"aliases": [source["alias"], "removed-source"]})
    assert response.status_code == 200, response.text
    assert [item["alias"] for item in response.json()["items"]] == [source["alias"]]
    assert (await api.post(path, json={"aliases": ["x"] * 101})).status_code == 422
    api.cookies.clear()
    await sign_up(api, users)
    assert (await api.post(path, json={"aliases": [source["alias"]]})).status_code == 404


async def test_coverage_counts_the_whole_paper_for_the_unsaved_draft(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    for handle, tag in (("demo", "Tech"), ("demo2", "Local"), ("demo3", "Other")):
        response = await api.post("/v1/sources", json={"type": "substack", "handle_or_url": handle})
        assert response.status_code == 201
        await api.put(f"/v1/sources/{response.json()['source_id']}/tags", json={"tags": [tag]})
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    source = (
        await api.get(f"/v1/profiles/{paper}/settings/sources", params={"q": "demo2"})
    ).json()["items"][0]
    path = f"/v1/profiles/{paper}/settings/coverage"
    draft = {
        "sections": [
            {"key": "news", "aliases": [], "tags": ["TECH"]},
            {"key": "local", "aliases": [source["alias"]], "tags": []},
        ]
    }
    response = await api.post(path, json=draft)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "total": 3,
        "routed": 2,
        "silent": 1,
        "sections": [
            {"key": "news", "sources": 1},
            {"key": "local", "sources": 1},
        ],
    }
    draft["sections"].append({"key": "all", "aliases": [], "tags": []})
    response = await api.post(path, json=draft)
    assert response.json()["routed"] == 3
    assert response.json()["sections"][-1]["sources"] == 3
    empty = await api.post(path, json={"sections": []})
    assert empty.json() == {"total": 3, "routed": 0, "silent": 3, "sections": []}
    overlapping = await api.post(path, json={"sections": [draft["sections"][0]] * 2})
    assert overlapping.json()["routed"] == 1
    marker = await api.post(
        path, json={"sections": [{"key": "marker", "aliases": [], "tags": ["substack"]}]}
    )
    # Manual tags follow composition, even when the marker is not suggested.
    assert marker.json()["routed"] == 3
    assert (await api.post(path, json={"sections": draft["sections"] * 9})).status_code == 422
    api.cookies.clear()
    await sign_up(api, users)
    assert (await api.post(path, json=draft)).status_code == 404


async def test_large_library_returns_bounded_pages_and_full_coverage(
    api: httpx.AsyncClient, users: list[str], session: AsyncSession
) -> None:
    await sign_up(api, users)
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    await session.execute(
        text(
            "WITH inserted AS ("
            " INSERT INTO sources (user_id, plugin_id, name, tags, config_hash) "
            " SELECT p.user_id, 'test', 'Fixture ' || n, ARRAY['Local'], 'fixture-' || n "
            " FROM papers p CROSS JOIN generate_series(1, 10000) n "
            " WHERE p.id = :paper RETURNING id, user_id, config_hash"
            ") INSERT INTO paper_sources (paper_id, source_id, user_id, alias) "
            " SELECT :paper, id, user_id, config_hash FROM inserted"
        ),
        {"paper": uuid.UUID(paper)},
    )
    await session.commit()
    user_id = (
        await session.execute(
            text("SELECT user_id FROM papers WHERE id = :paper"), {"paper": uuid.UUID(paper)}
        )
    ).scalar_one()
    plan = await session.execute(
        text(
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT s.id, ps.alias, s.name, s.tags "
            "FROM paper_sources ps JOIN LATERAL "
            "(SELECT id, user_id, name, tags, removed_at FROM sources "
            "WHERE id = ps.source_id OFFSET 0) s ON s.user_id = ps.user_id "
            "WHERE ps.user_id = :user_id "
            "AND ps.paper_id = :paper AND s.removed_at IS NULL "
            "AND (strpos(lower(s.name), 'fixture') > 0 OR strpos(lower(ps.alias), 'fixture') > 0 "
            "OR EXISTS (SELECT 1 FROM unnest(s.tags) tag WHERE strpos(lower(tag), 'fixture') > 0)) "
            "AND (lower(ps.alias), s.id) > "
            "('', CAST('00000000-0000-0000-0000-000000000000' AS uuid)) "
            "ORDER BY lower(ps.alias), s.id LIMIT 26"
        ),
        {"paper": uuid.UUID(paper), "user_id": user_id},
    )
    plan_data = plan.scalar_one()[0]
    print(
        "10,000-source query plan:",
        f"{plan_data['Plan']['Node Type']} with "
        f"{plan_data['Plan']['Shared Hit Blocks']} shared hits;",
        f"{plan_data['Execution Time']:.1f} ms execution",
    )
    start = time.perf_counter()
    page = await api.get(f"/v1/profiles/{paper}/settings/sources", params={"q": "fixture"})
    search_ms = (time.perf_counter() - start) * 1000
    assert page.status_code == 200, page.text
    assert len(page.json()["items"]) == 25
    assert page.json()["next_cursor"]
    start = time.perf_counter()
    coverage = await api.post(
        f"/v1/profiles/{paper}/settings/coverage",
        json={"sections": [{"key": "local", "aliases": [], "tags": ["Local"]}]},
    )
    coverage_ms = (time.perf_counter() - start) * 1000
    assert coverage.status_code == 200, coverage.text
    assert coverage.json()["total"] == coverage.json()["routed"] == 10000
    tags = await api.get(f"/v1/profiles/{paper}/settings/tags", params={"q": "local"})
    assert tags.status_code == 200
    assert tags.json()["items"] == ["Local"]
    print(f"10,000 sources: page 25 rows in {search_ms:.1f} ms; coverage in {coverage_ms:.1f} ms")
