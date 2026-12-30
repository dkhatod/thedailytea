"""Onboarding auto-generates present sections and routes sources through the real API and DB."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from app.services.edition_replay import replay_edition
from tests.compose_fixtures import seed_item
from tests.feeds import sign_up

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)

EXPECTED_HOMES = {
    "platformer": "technology",
    "the-ankler": "entertainment",
    "switched-on-pop": "listening",
    "blackbirdspyplane": "topic-culture",
    "doomberg": "business",
    "velvetnoise": "long_reads",
    "ethoslab": "youtube",
    "super-eyepatch-wolf": "youtube",
    "michael-reeves": "youtube",
    "optimum": "youtube",
    "nevertoosmall": "youtube",
    "news-space": "topic-space-exploration",
    "the-verge": "technology",
    "smitten-kitchen": "practical",
}

EXPECTED_SECTIONS = {
    "news",
    "technology",
    "business",
    "entertainment",
    "topic-culture",
    "topic-space-exploration",
    "watching",
    "youtube",
    "listening",
    "long_reads",
    "practical",
    "more",
}


def config_from_get(body: dict) -> dict:
    return {
        "sections": [
            {key: value for key, value in row.items() if key != "origin"}
            for row in body["sections"]
        ],
        "routes": [
            {"source": r["source"], "section": r["section"], "relation": r["relation"]}
            for r in body["routes"]
        ],
        "graph": body["graph"],
    }


def _feed_payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: a test story for the edition.",
        "author": "Ana Ruiz",
        "published_at": NOW.isoformat(),
        "body": [
            {"kind": "paragraph", "text": f"{title}: the board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


def _video_payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": "A build and an experiment for the test edition.",
        "body": [{"kind": "paragraph", "text": "The channel builds a redstone door."}],
        "video": {"id": "vid-one", "channel_title": "EthosLab"},
    }


async def _source_rows(session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID):
    result = await session.execute(
        text(
            "SELECT ps.source_id, ps.alias, ps.section_key, s.plugin_id"
            " FROM paper_sources ps JOIN sources s ON s.id = ps.source_id"
            " AND s.user_id = ps.user_id WHERE ps.paper_id = :p AND ps.user_id = :u"
            " ORDER BY ps.alias"
        ),
        {"p": paper_id, "u": user_id},
    )
    return {row["alias"]: dict(row) for row in result.mappings()}


async def test_prepare_generates_present_sections_and_source_homes(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    paper = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    response = await api.get(f"/v1/papers/{paper}/sections")
    assert response.status_code == 200, response.text
    body = response.json()
    by_id = {row["id"]: row for row in body["sections"]}
    assert set(by_id) == EXPECTED_SECTIONS
    assert by_id["youtube"]["parent"] == "watching"
    assert by_id["technology"]["parent"] == "news"
    assert by_id["topic-culture"]["parent"] == "news"
    assert by_id["topic-space-exploration"]["parent"] == "news"
    assert by_id["more"]["fallback"] is True
    homes = {row["source"]: row["section"] for row in body["routes"] if row["relation"] == "home"}
    assert homes == EXPECTED_HOMES
    rows = await _source_rows(session, user_id, uuid.UUID(paper))
    assert {alias: row["section_key"] for alias, row in rows.items()} == EXPECTED_HOMES


async def test_selection_shrinks_generated_sections_and_keeps_other_users_whole(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    listed = (await api.get(f"/v1/papers/{paper}/sources")).json()
    keep = next(source for source in listed if source["name"] == "EthosLab")
    shown = [source["id"] for source in listed]
    built = await api.post(
        "/v1/onboarding",
        json={"skip_setup": True, "selection": {"shown": shown, "selected": [keep["id"]]}},
    )
    assert built.status_code == 202, built.text
    shrunk = (await api.get(f"/v1/papers/{paper}/sections")).json()
    assert {row["id"] for row in shrunk["sections"]} == {"watching", "youtube", "more"}
    assert shrunk["routes"] == [
        {
            "source": "ethoslab",
            "source_id": keep["id"],
            "section": "youtube",
            "relation": "home",
        }
    ]

    api.cookies.clear()
    await sign_up(api, users)
    other = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    whole = (await api.get(f"/v1/papers/{other}/sections")).json()
    assert {row["id"] for row in whole["sections"]} == EXPECTED_SECTIONS
    assert {r["source"]: r["section"] for r in whole["routes"] if r["relation"] == "home"} == (
        EXPECTED_HOMES
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM paper_sources WHERE paper_id = :p"), {"p": uuid.UUID(paper)}
        )
        == 1
    )


async def test_existing_paper_is_not_reseeded_or_homed_by_onboarding_prepare(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    created = await api.post("/v1/papers", json={"name": "Old paper"})
    assert created.status_code == 201, created.text
    paper = created.json()["id"]
    added = await api.post(
        "/v1/sources/feed",
        json={"url": "https://hnrss.org/frontpage", "paper_id": paper, "verify": False},
    )
    assert added.status_code == 201, added.text
    await session.execute(
        text("UPDATE paper_sources SET section_key = NULL WHERE paper_id = :p AND user_id = :u"),
        {"p": uuid.UUID(paper), "u": user_id},
    )
    await session.commit()
    prepared = await api.get("/v1/onboarding/paper")
    assert prepared.status_code == 200, prepared.text
    assert prepared.json() == {"paper_id": paper, "name": "Old paper"}
    home = await session.scalar(
        text("SELECT section_key FROM paper_sources WHERE paper_id = :p AND user_id = :u"),
        {"p": uuid.UUID(paper), "u": user_id},
    )
    assert home is None
    assert (
        await session.scalar(
            text("SELECT count(*) FROM paper_sections WHERE paper_id = :p AND user_id = :u"),
            {"p": uuid.UUID(paper), "u": user_id},
        )
        == 0
    )


async def test_later_sources_use_their_defined_category_and_unknown_falls_back_to_more(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    paper = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    listed = (await api.get(f"/v1/papers/{paper}/sources")).json()
    keep = next(source for source in listed if source["name"] == "EthosLab")
    shown = [source["id"] for source in listed]
    await api.post(
        "/v1/onboarding",
        json={"skip_setup": True, "selection": {"shown": shown, "selected": [keep["id"]]}},
    )
    practical = await api.post(
        "/v1/sources/feed",
        json={
            "url": "https://smitten.example/feed",
            "paper_id": paper,
            "tags": ["food"],
            "verify": False,
        },
    )
    assert practical.status_code == 201, practical.text
    unknown = await api.post(
        "/v1/sources/substack",
        json={
            "handle_or_url": "https://mysterypub.substack.com",
            "paper_id": paper,
            "tags": ["unclassified"],
            "verify": False,
        },
    )
    assert unknown.status_code == 201, unknown.text
    rows = await _source_rows(session, user_id, uuid.UUID(paper))
    assert rows[practical.json()["alias"]]["section_key"] == "practical"
    assert rows[unknown.json()["alias"]]["section_key"] == "more"
    sections = (await api.get(f"/v1/papers/{paper}/sections")).json()
    ids = [row["id"] for row in sections["sections"]]
    assert len(ids) == len(set(ids))
    assert {"watching", "youtube", "practical", "more"} <= set(ids)
    homes = {
        row["source"]: row["section"] for row in sections["routes"] if row["relation"] == "home"
    }
    assert homes["ethoslab"] == "youtube"
    assert homes[practical.json()["alias"]] == "practical"
    assert homes[unknown.json()["alias"]] == "more"


async def test_composer_routes_source_items_to_their_generated_sections(
    api: httpx.AsyncClient,
    session: AsyncSession,
    users: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = await sign_up(api, users)
    paper = uuid.UUID((await api.get("/v1/onboarding/paper")).json()["paper_id"])
    unknown = await api.post(
        "/v1/sources/substack",
        json={
            "handle_or_url": "https://unknownpub.substack.com",
            "paper_id": str(paper),
            "tags": ["unclassified"],
            "verify": False,
        },
    )
    assert unknown.status_code == 201, unknown.text
    unknown_alias = unknown.json()["alias"]
    rows = await _source_rows(session, user_id, paper)
    seeds: list[tuple[str, str, str, dict[str, object]]] = [
        ("ethoslab", "video", "Minecraft build one", _video_payload("Minecraft build one")),
        ("platformer", "article", "Platforms and policy", _feed_payload("Platforms and policy")),
        ("doomberg", "article", "Energy and markets", _feed_payload("Energy and markets")),
        ("switched-on-pop", "article", "A pop song", _feed_payload("A pop song")),
        ("blackbirdspyplane", "article", "Style notes", _feed_payload("Style notes")),
        ("velvetnoise", "article", "Personal essay", _feed_payload("Personal essay")),
        (
            "news-space",
            "article",
            "Space launch",
            {
                "title": "Space launch",
                "url": "https://news.google.com/rss/articles/test",
                "summary": "From The Wire.",
                "topics": ["space-exploration"],
                "coverage": {"outlets": ["The Wire", "The Post"]},
            },
        ),
        ("the-verge", "article", "A device review", _feed_payload("A device review")),
        (unknown_alias, "article", "Unknown filed", _feed_payload("Unknown filed")),
        (
            "smitten-kitchen",
            "article",
            "A pantry soup",
            {
                **_feed_payload("A pantry soup"),
                "shape": "procedure",
                "steps": ["Warm the oil and cook the onion.", "Add the broth and simmer."],
                "ingredients": ["2 tablespoons olive oil", "1 onion"],
                "total_time": "30 min",
            },
        ),
    ]
    item_ids = {}
    for alias, item_type, title, payload in seeds:
        item_id, _version = await seed_item(
            session,
            user_id=user_id,
            source_id=rows[alias]["source_id"],
            external_id=f"{alias}-one",
            title=title,
            url=f"https://example.test/{alias}-one",
            published_at=NOW,
            item_type=item_type,
            payload=payload,
        )
        item_ids[alias] = str(item_id)
    await session.flush()
    for target in (
        "app.services.curated_recipe.engine_revision_for_publish",
        "app.services.compose_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda _revision="rev-test": _revision)
    edition = await ComposeService(session).compose(paper, now=NOW, trigger="manual")
    plan = await session.scalar(
        text("SELECT composition_plan FROM editions WHERE id = :e"), {"e": edition}
    )
    desks = {desk["desk_id"]: desk for desk in plan["editorial"]["desks"]}
    routed = {item_id: desk_id for desk_id, desk in desks.items() for item_id in desk["item_ids"]}
    expected = {
        "ethoslab": "youtube",
        "platformer": "technology",
        "doomberg": "business",
        "switched-on-pop": "listening",
        "blackbirdspyplane": "topic-culture",
        "velvetnoise": "long_reads",
        "news-space": "topic-space-exploration",
        "the-verge": "technology",
        "smitten-kitchen": "practical",
        unknown_alias: "more",
    }
    assert {alias: routed[item_ids[alias]] for alias in expected} == expected
    assert "news" not in routed.values()
    assert desks["youtube"]["name"] == "YouTube"
    assert desks["technology"]["name"] == "Technology"
    assert desks["topic-culture"]["name"] == "Culture"
    assert desks["topic-space-exploration"]["name"] == "Space Exploration"
    page_plan = await session.scalar(
        text("SELECT page_plan FROM edition_page_plans WHERE edition_id = :e AND frame_id = 'a4'"),
        {"e": edition},
    )
    page_desks = {page.get("desk") for page in page_plan["pages"]}
    assert {"technology", "listening"} <= page_desks, sorted(page_desks)
    contents = next(page for page in page_plan["pages"] if page["role"] == "contents")
    contents_text = " ".join(
        line["text"]
        for primitive in contents["primitives"]
        if primitive.get("type") == "text"
        for line in primitive.get("lines") or []
    )
    for name in (
        "YouTube",
        "Technology",
        "Culture",
        "Listening",
        "Long reads",
        "Practical",
        "Business",
        "Space Exploration",
    ):
        assert name in contents_text, name
    cover = next(page for page in page_plan["pages"] if page["role"] == "cover")
    assert item_ids["ethoslab"] in {primitive.get("item_id") for primitive in cover["primitives"]}
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete


async def test_generated_sections_are_editable_and_tenant_scoped(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    before = (await api.get(f"/v1/papers/{paper}/sections")).json()
    payload = config_from_get(before)
    for row in payload["sections"]:
        if row["id"] == "youtube":
            row["name"] = "Videos"
    saved = await api.put(f"/v1/papers/{paper}/sections", json=payload)
    assert saved.status_code == 200, saved.text
    codes = [change["code"] for change in saved.json()["receipt"]["changes"]]
    assert "section_updated" in codes
    after = (await api.get(f"/v1/papers/{paper}/sections")).json()
    youtube = next(row for row in after["sections"] if row["id"] == "youtube")
    assert youtube["name"] == "Videos" and youtube["parent"] == "watching"
    source_id = next(
        r["source_id"]
        for r in after["routes"]
        if r["source"] == "ethoslab" and r["relation"] == "home"
    )
    moved = await api.put(
        f"/v1/papers/{paper}/sources/{source_id}",
        json={"desk": "listening"},
    )
    assert moved.status_code == 200, moved.text
    routed = (await api.get(f"/v1/papers/{paper}/sections")).json()
    homes = {r["source"]: r["section"] for r in routed["routes"] if r["relation"] == "home"}
    assert homes["ethoslab"] == "listening"

    api.cookies.clear()
    await sign_up(api, users)
    other = (await api.get("/v1/onboarding/paper")).json()["paper_id"]
    theirs = (await api.get(f"/v1/papers/{other}/sections")).json()
    their_youtube = next(row for row in theirs["sections"] if row["id"] == "youtube")
    assert their_youtube["name"] == "YouTube"
    assert (await api.put(f"/v1/papers/{paper}/sections", json=payload)).status_code == 404
    assert (
        await api.put(f"/v1/papers/{paper}/sources/{source_id}", json={"desk": "more"})
    ).status_code == 404
    assert (
        await api.put(f"/v1/papers/{other}/sources/{source_id}", json={"desk": "more"})
    ).status_code == 404
