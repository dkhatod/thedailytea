"""Paper sections and routing through the real API and database (slow).

Proves custom top-level sections and one-level subsections, source Home/Also/Never routes,
real pool material offers from plugin declarations, deterministic forecast reasons, delete to
Unfiled without destroying content or a frozen edition, tenancy 404s, and plugin add/remove
data-only capability changes.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_source
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, make_source, reader
from tests.test_curated_compose_db import NOW as CURATED_NOW
from tests.test_curated_compose_db import paper as curated_paper
from tests.test_curated_compose_db import payload as rss_payload

pytestmark = pytest.mark.slow


def config_from_get(body: dict[str, Any]) -> dict[str, Any]:
    sections = []
    for row in body["sections"]:
        sections.append({key: value for key, value in row.items() if key != "origin"})
    return {
        "sections": sections,
        "routes": [
            {"source": r["source"], "section": r["section"], "relation": r["relation"]}
            for r in body["routes"]
        ],
        "graph": body["graph"],
    }


def custom(
    section_id: str,
    *,
    position: int = 100,
    parent: str | None = None,
    allowed: list[str] | None = None,
    required: list[str] | None = None,
    priority: int = 0,
    cap: int | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    constraints: dict[str, Any] = {}
    if allowed is not None:
        constraints["allowed_capabilities"] = allowed
    if required:
        constraints["required_capabilities"] = required
    return {
        "id": section_id,
        "name": name or section_id.title(),
        "parent": parent,
        "position": position,
        "hidden": False,
        "room": "usual",
        "priority": priority,
        "cap": cap,
        "fallback": False,
        "intent": {"emphasis": "image_first"},
        "mode": "derived",
        "constraints": constraints,
    }


async def test_sections_get_put_custom_subsection_and_legacy_desks_stay(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper,), alias="alpha")
    await session.commit()
    before = await client.get(f"/v1/papers/{paper}/sections")
    assert before.status_code == 200, before.text
    body = before.json()
    assert body["rooms"] == ["less", "usual", "more"]
    assert body["sections"] and all(row["origin"] == "style" for row in body["sections"])
    payload = config_from_get(body)
    payload["sections"].extend(
        [
            custom("zines", allowed=["body"], priority=2, cap=2, position=100),
            custom("pulp", parent="zines", allowed=["body"], priority=5, position=0),
        ]
    )
    payload["routes"] = [{"source": "alpha", "section": "zines", "relation": "home"}]
    saved = await client.put(f"/v1/papers/{paper}/sections", json=payload)
    assert saved.status_code == 200, saved.text
    out = saved.json()
    codes = [change["code"] for change in out["receipt"]["changes"]]
    assert "section_created" in codes and "route_added" in codes
    zines = next(row for row in out["sections"]["sections"] if row["id"] == "zines")
    pulp = next(row for row in out["sections"]["sections"] if row["id"] == "pulp")
    assert zines["origin"] == "custom" and zines["room"] == "usual"
    assert zines["priority"] == 2 and zines["cap"] == 2
    assert pulp["parent"] == "zines" and pulp["origin"] == "custom"
    route = out["sections"]["routes"][0]
    assert route == {
        "source": "alpha",
        "source_id": str(source_id),
        "section": "zines",
        "relation": "home",
    }
    again = await client.get(f"/v1/papers/{paper}/sections")
    assert again.status_code == 200
    assert any(row["id"] == "pulp" and row["parent"] == "zines" for row in again.json()["sections"])
    desks = await client.get(f"/v1/papers/{paper}/desks")
    assert desks.status_code == 200, desks.text
    assert "zines" not in {row["desk_id"] for row in desks.json()["desks"]}
    reset = await client.put(f"/v1/papers/{paper}/desks", json={"desks": []})
    assert reset.status_code == 200, reset.text
    preserved = await client.get(f"/v1/papers/{paper}/sections")
    assert any(row["id"] == "zines" for row in preserved.json()["sections"])


async def test_preview_forecasts_real_pool_with_home_cap_recency_and_reasons(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    source_id = await make_source(session, user_id=user_id, papers=(paper,), alias="alpha")
    legacy_id = await make_source(session, user_id=user_id, papers=(paper,), alias="beta")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    for index, title in enumerate(("Harbour one", "Harbour two", "Harbour three")):
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"harbour-{index}",
            title=title,
            url=f"https://example.test/harbour-{index}",
            published_at=CURATED_NOW.replace(hour=6 + index),
            payload=rss_payload(title),
        )
    await seed_item(
        session,
        user_id=user_id,
        source_id=legacy_id,
        external_id="legacy-1",
        title="Undeclared material",
        url="https://example.test/legacy",
        published_at=CURATED_NOW,
        item_type="article",
        payload=rss_payload("Undeclared material"),
    )
    await session.commit()
    before = await client.get(f"/v1/papers/{paper}/sections")
    payload = config_from_get(before.json())
    style_ids = [row["id"] for row in before.json()["sections"]]
    payload["sections"].extend(
        [
            custom("stories", allowed=["body"], priority=1, cap=2, position=100),
            custom("gallery", allowed=["tracklist"], position=101),
        ]
    )
    payload["routes"] = [
        {"source": "alpha", "section": "stories", "relation": "home"},
        *[{"source": "alpha", "section": section, "relation": "never"} for section in style_ids],
    ]
    preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={"config": payload})
    assert preview.status_code == 200, preview.text
    forecast = preview.json()["forecast"]
    stories = next(s for s in forecast["sections"] if s["section"] == "stories")
    assert [item["title"] for item in stories["items"]] == ["Harbour three", "Harbour two"]
    assert [item["position"] for item in stories["items"]] == [0, 1]
    home = stories["items"][0]
    reason_codes = [reason["code"] for reason in home["reasons"]]
    assert "routing.source_home" in reason_codes
    assert "routing.capability_accepted" in reason_codes
    assert "routing.recency_ordered" in reason_codes
    assert all(reason["kind"] == "desk" for reason in home["reasons"])
    assert [item["title"] for item in forecast["unfiled"]] == ["Harbour one"]
    unfiled_codes = [reason["code"] for reason in forecast["unfiled"][0]["reasons"]]
    assert "routing.cap_full" in unfiled_codes
    assert "routing.capability_not_allowed" in unfiled_codes
    assert "routing.unfiled" in unfiled_codes
    top_codes = [reason["code"] for reason in forecast["reasons"]]
    assert "routing.material_undeclared" in top_codes
    undeclared = next(
        reason for reason in forecast["reasons"] if reason["code"] == "routing.material_undeclared"
    )
    assert undeclared["params"] == {"plugin": "test", "kind": "article"}
    unchanged = await client.get(f"/v1/papers/{paper}/sections")
    assert not any(row["id"] == "stories" for row in unchanged.json()["sections"])


async def test_preview_respects_stored_source_homes_before_style_claims(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    recipe_id = await make_source(
        session, user_id=user_id, papers=(paper,), alias="recipes", desk="practical"
    )
    verge_id = await make_source(
        session, user_id=user_id, papers=(paper,), alias="verge", desk="technology"
    )
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = ANY(:ids)"),
        {"ids": [recipe_id, verge_id]},
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=recipe_id,
        external_id="cocoa-almonds",
        title="Cocoa dusted almonds",
        url="https://example.test/cocoa",
        published_at=CURATED_NOW,
        payload=rss_payload("Cocoa dusted almonds"),
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=verge_id,
        external_id="verge-1",
        title="A technology report",
        url="https://example.test/verge",
        published_at=CURATED_NOW,
        payload=rss_payload("A technology report"),
    )
    await session.commit()
    preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={})
    assert preview.status_code == 200, preview.text
    sections = {row["section"]: row for row in preview.json()["forecast"]["sections"]}
    practical = sections["practical"]["items"]
    technology = sections["technology"]["items"]
    assert [item["title"] for item in practical] == ["Cocoa dusted almonds"]
    assert "routing.source_home" in [reason["code"] for reason in practical[0]["reasons"]]
    assert [item["title"] for item in technology] == ["A technology report"]
    assert "routing.source_home" in [reason["code"] for reason in technology[0]["reasons"]]
    assert sections["news"]["items"] == []


async def test_delete_section_moves_sources_and_material_to_unfiled_without_destroying(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await curated_paper(session, user_id=user_id)
    await session.commit()
    edition = await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    frozen_before = await session.scalar(
        text(
            "SELECT composition_plan::text FROM editions WHERE id = :e AND user_id = :u"
            " AND paper_id = :p"
        ),
        {"e": edition, "u": user_id, "p": paper},
    )
    before = await client.get(f"/v1/papers/{paper}/sections")
    payload = config_from_get(before.json())
    style_ids = [row["id"] for row in before.json()["sections"]]
    payload["sections"].append(custom("stories", allowed=["body"], position=200))
    payload["routes"] = [{"source": "alpha", "section": "stories", "relation": "home"}]
    saved = await client.put(f"/v1/papers/{paper}/sections", json=payload)
    assert saved.status_code == 200, saved.text
    preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={})
    assert preview.status_code == 200, preview.text
    stories = next(s for s in preview.json()["forecast"]["sections"] if s["section"] == "stories")
    assert stories["items"]
    proposed = config_from_get((await client.get(f"/v1/papers/{paper}/sections")).json())
    proposed["sections"] = [row for row in proposed["sections"] if row["id"] != "stories"]
    proposed["routes"] = [
        {"source": "alpha", "section": section, "relation": "never"} for section in style_ids
    ]
    after_preview = await client.post(
        f"/v1/papers/{paper}/routing/preview", json={"config": proposed}
    )
    assert after_preview.status_code == 200, after_preview.text
    routed = after_preview.json()
    assert len(routed["receipt"]["unfiled"]) >= 1
    assert routed["forecast"]["sections"]
    assert all(not s["items"] for s in routed["forecast"]["sections"])
    assert routed["forecast"]["unfiled"]
    deleted = await client.put(f"/v1/papers/{paper}/sections", json=proposed)
    assert deleted.status_code == 200, deleted.text
    receipt = deleted.json()["receipt"]
    assert any(
        change["code"] == "section_deleted" and change["section"] == "stories"
        for change in receipt["changes"]
    )
    assert receipt["dropped_routes"] == [
        {"source": "alpha", "section": "stories", "relation": "home"}
    ]
    assert receipt["unfiled_sources"] == [
        {"source": "alpha", "from_section": "stories", "code": "section_deleted"}
    ]
    saved_preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={})
    assert saved_preview.status_code == 200, saved_preview.text
    assert saved_preview.json()["forecast"]["unfiled"]
    link = await session.scalar(
        text(
            "SELECT section_key FROM paper_sources WHERE paper_id = :p AND user_id = :u"
            " AND alias = 'alpha'"
        ),
        {"p": paper, "u": user_id},
    )
    assert link is None
    items = await session.scalar(
        text(
            "SELECT count(*) FROM items WHERE user_id = :u AND source_id IN"
            " (SELECT id FROM sources WHERE user_id = :u AND name = 'alpha')"
        ),
        {"u": user_id},
    )
    assert items and items >= 1
    frozen_after = await session.scalar(
        text(
            "SELECT composition_plan::text FROM editions WHERE id = :e AND user_id = :u"
            " AND paper_id = :p"
        ),
        {"e": edition, "u": user_id, "p": paper},
    )
    assert frozen_after == frozen_before


async def test_tenancy_404_and_invalid_config_refusals(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await make_source(session, user_id=user_id, papers=(paper,), alias="alpha")
    await session.commit()
    body = config_from_get((await client.get(f"/v1/papers/{paper}/sections")).json())
    bad_source = {
        **body,
        "routes": [{"source": "ghost", "section": body["sections"][0]["id"], "relation": "home"}],
    }
    refused = await client.put(f"/v1/papers/{paper}/sections", json=bad_source)
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == "invalid_section_config"
    arranged = {
        **body,
        "sections": [
            *body["sections"],
            {**custom("notes", allowed=["body"]), "mode": "arranged"},
        ],
    }
    refused = await client.put(f"/v1/papers/{paper}/sections", json=arranged)
    assert refused.status_code == 422
    assert refused.json()["code"] == "invalid_section_config"
    extra = {
        **body,
        "sections": [
            *body["sections"],
            {
                **custom("notes", allowed=["body"]),
                "constraints": {"allowed_capabilities": ["body"], "forbidden": ["alpha"]},
            },
        ],
    }
    refused = await client.put(f"/v1/papers/{paper}/sections", json=extra)
    assert refused.status_code == 422
    assert refused.json()["code"] == "invalid_section_config"
    nested = {
        **body,
        "sections": [
            *body["sections"],
            custom("a-section", position=300),
            custom("b-section", parent="a-section", position=0),
            custom("c-section", parent="b-section", position=0),
        ],
    }
    refused = await client.put(f"/v1/papers/{paper}/sections", json=nested)
    assert refused.status_code == 422
    other = await reader(client, session)
    assert other != user_id
    assert (await client.get(f"/v1/papers/{paper}/sections")).status_code == 404
    assert (await client.put(f"/v1/papers/{paper}/sections", json=body)).status_code == 404
    assert (await client.post(f"/v1/papers/{paper}/routing/preview", json={})).status_code == 404


async def test_sections_put_preserves_desk_cloth_and_carried_reader_rows(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    reader_choice = {
        "desk_id": "reader_blockbusters",
        "room": "usual",
        "hidden": False,
        "position": None,
        "name": "Blockbusters",
        "parent_desk_id": "news",
        "cloth": "wine",
    }
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {
                    "desk_id": "news",
                    "room": "usual",
                    "hidden": False,
                    "position": None,
                    "cloth": "wine",
                },
                {"desk_id": "anime", "room": "less", "hidden": False, "position": 7},
                reader_choice,
            ]
        },
    )
    assert put.status_code == 200, put.text
    body = (await client.get(f"/v1/papers/{paper}/sections")).json()
    payload = config_from_get(body)
    payload["sections"].append(custom("zines", position=100))
    saved = await client.put(f"/v1/papers/{paper}/sections", json=payload)
    assert saved.status_code == 200, saved.text
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    news = next(row for row in desks if row["desk_id"] == "news")
    assert news["cloth"] == "wine" and news["stated"] is True
    mine = next(row for row in desks if row["desk_id"] == "reader_blockbusters")
    assert mine["name"] == "Blockbusters"
    assert mine["parent"] == "news"
    assert mine["cloth"] == "wine"
    assert mine["stated"] is True
    reset_payload = {**payload, "sections": [s for s in payload["sections"] if s["id"] != "anime"]}
    reset = await client.put(f"/v1/papers/{paper}/sections", json=reset_payload)
    assert reset.status_code == 200, reset.text
    reset_desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    anime = next(row for row in reset_desks if row["desk_id"] == "anime")
    assert anime["room"] == "usual" and anime["position"] is None and anime["stated"] is False
    news_after = next(row for row in reset_desks if row["desk_id"] == "news")
    assert news_after["cloth"] == "wine" and news_after["stated"] is True
    mine_after = next(row for row in reset_desks if row["desk_id"] == "reader_blockbusters")
    assert mine_after["parent"] == "news" and mine_after["cloth"] == "wine"
    preserved = (await client.get(f"/v1/papers/{paper}/sections")).json()
    assert any(row["id"] == "zines" for row in preserved["sections"])


async def test_home_move_receipt_is_not_unfiled_until_the_home_is_removed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await make_source(session, user_id=user_id, papers=(paper,), alias="alpha")
    await session.commit()
    body = (await client.get(f"/v1/papers/{paper}/sections")).json()
    home_a = body["sections"][0]["id"]
    base = config_from_get(body)
    first = {**base, "routes": [{"source": "alpha", "section": home_a, "relation": "home"}]}
    r1 = await client.put(f"/v1/papers/{paper}/sections", json=first)
    assert r1.status_code == 200, r1.text
    second_payload = {
        **base,
        "sections": [*base["sections"], custom("zines", position=100)],
        "routes": [{"source": "alpha", "section": "zines", "relation": "home"}],
    }
    r2 = await client.put(f"/v1/papers/{paper}/sections", json=second_payload)
    assert r2.status_code == 200, r2.text
    moved = r2.json()["receipt"]
    assert moved["dropped_routes"] == [{"source": "alpha", "section": home_a, "relation": "home"}]
    assert moved["unfiled_sources"] == []
    removed_payload = {**second_payload, "routes": []}
    r3 = await client.put(f"/v1/papers/{paper}/sections", json=removed_payload)
    assert r3.status_code == 200, r3.text
    assert r3.json()["receipt"]["unfiled_sources"] == [
        {"source": "alpha", "from_section": "zines", "code": "route_removed"}
    ]


async def test_custom_section_id_colliding_with_carried_row_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {"desk_id": "news", "room": "usual", "hidden": False, "position": None},
                {
                    "desk_id": "reader_blockbusters",
                    "room": "usual",
                    "hidden": False,
                    "position": None,
                    "name": "Blockbusters",
                    "parent_desk_id": "news",
                    "cloth": "wine",
                },
            ]
        },
    )
    assert put.status_code == 200, put.text
    await session.execute(
        text(
            "INSERT INTO paper_sections"
            " (paper_id, user_id, section_key, room, hidden)"
            " VALUES (:p, :u, 'topic-archaeology', 'usual', false)"
        ),
        {"p": paper, "u": user_id},
    )
    await session.commit()
    body = (await client.get(f"/v1/papers/{paper}/sections")).json()
    for colliding in ("reader_blockbusters", "topic-archaeology"):
        payload = config_from_get(body)
        payload["sections"].append(custom(colliding, position=100))
        saved = await client.put(f"/v1/papers/{paper}/sections", json=payload)
        assert saved.status_code == 422, saved.text
        assert saved.json()["code"] == "invalid_section_config"
        preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={"config": payload})
        assert preview.status_code == 422, preview.text
    preserved = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sections WHERE paper_id = :p AND user_id = :u"
            " AND section_key = ANY(:keys)"
        ),
        {"p": paper, "u": user_id, "keys": ["reader_blockbusters", "topic-archaeology"]},
    )
    assert preserved == 2


async def test_plugin_materials_added_and_removed_changes_offers_and_routing_data_only(
    client: httpx.AsyncClient, session: AsyncSession, tmp_path: Any, monkeypatch: Any
) -> None:
    from app.curated.facts import FactsError
    from app.services import section_material_capture as capture_service
    from app.services.paper_sections import preview_routing

    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    source_id = await seed_source(session, user_id=user_id, alias="zine")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'zine_press' WHERE id = :s"), {"s": source_id}
    )
    await link_source(session, user_id=user_id, profile_id=paper, source_id=source_id, alias="zine")
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="issue-1",
        title="Issue one",
        url="https://example.test/issue-1",
        published_at=CURATED_NOW,
        item_type="zine_issue",
        payload={"title": "Issue one", "summary": "A zine issue."},
    )
    await session.commit()
    from app.curated.contracts.paper_sections import (
        PaperSectionConfig,
        PaperSectionSpec,
        RoutingPreview,
        SourceRoute,
    )
    from app.curated.contracts.procedural_section import SectionConstraints

    proposed = PaperSectionConfig(
        sections=(
            PaperSectionSpec(
                id="zines",
                name="Zines",
                position=100,
                constraints=SectionConstraints(allowed_capabilities=("body",)),
            ),
        ),
        routes=(SourceRoute(source="zine", section="zines", relation="home"),),
    )
    empty_root = tmp_path / "empty"
    empty_root.mkdir()
    missing = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=proposed,
        now=CURATED_NOW,
        plugins_dir=empty_root,
    )
    assert isinstance(missing, RoutingPreview)
    assert not next(s for s in missing.forecast.sections if s.section == "zines").items
    assert any(reason.code == "routing.material_undeclared" for reason in missing.forecast.reasons)
    plugin_root = tmp_path / "plugins"
    plugin = plugin_root / "zine_press"
    plugin.mkdir(parents=True)
    (plugin / "plugin.toml").write_text(
        'id = "zine_press"\nname = "Zine press"\nversion = "1.0.0"\n'
        'sdk = ">=1.0,<2.0"\nproduces = ["zine_issue@1"]\n',
        encoding="utf-8",
    )
    (plugin / "materials.json").write_text(
        json.dumps({"schema": 1, "materials": {"zine_issue": ["body", "deck"]}}),
        encoding="utf-8",
    )
    added = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=proposed,
        now=CURATED_NOW,
        plugins_dir=plugin_root,
    )
    zines = next(s for s in added.forecast.sections if s.section == "zines")
    assert [item.title for item in zines.items] == ["Issue one"], [
        (reason.code, reason.params) for reason in added.forecast.reasons
    ]
    assert zines.items[0].kind == "zine_issue"
    assert zines.items[0].capabilities == ("body", "deck")
    assert any(reason.code == "routing.capability_accepted" for reason in zines.items[0].reasons)

    def unreadable(*_args: Any, **_kwargs: Any) -> Any:
        raise FactsError("unreadable")

    monkeypatch.setattr(capture_service, "facts_with_memo", unreadable)
    unreadable_preview = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=proposed,
        now=CURATED_NOW,
        plugins_dir=plugin_root,
    )
    monkeypatch.undo()
    assert any(
        reason.code == "routing.material_unreadable"
        for reason in unreadable_preview.forecast.reasons
    )
    (plugin / "materials.json").unlink()
    removed = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=proposed,
        now=CURATED_NOW,
        plugins_dir=plugin_root,
    )
    assert not next(s for s in removed.forecast.sections if s.section == "zines").items
    assert any(
        reason.code == "routing.material_undeclared" and reason.params.get("plugin") == "zine_press"
        for reason in removed.forecast.reasons
    )
    still_source = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sources"
            " WHERE user_id = :u AND paper_id = :p AND alias = 'zine'"
        ),
        {"u": user_id, "p": paper},
    )
    assert still_source == 1
    (plugin / "materials.json").write_text(
        json.dumps({"schema": 1, "materials": {"zine_issue": []}}), encoding="utf-8"
    )
    invalid = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=proposed,
        now=CURATED_NOW,
        plugins_dir=plugin_root,
    )
    assert any(reason.code == "routing.material_invalid" for reason in invalid.forecast.reasons)


async def test_preview_without_sources_states_no_sources(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from app.services.paper_sections import preview_routing

    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    preview = await preview_routing(
        session,
        user_id=user_id,
        paper_id=paper,
        proposed=None,
        now=CURATED_NOW,
    )
    assert any(reason.code == "routing.no_sources" for reason in preview.forecast.reasons)
