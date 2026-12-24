"""The owner-scoped EPUB 3 accessible twin export of a frozen edition."""

from __future__ import annotations

import io
import re
import uuid
import zipfile
from xml.etree import ElementTree

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.editorial import EditorialPlan
from app.services.accessible_twin import linear_item_order
from tests.edition_manifest_fixtures import (
    clone_edition,
    insert_synthetic_edition,
    publish_edition,
    seed_paper,
    simple_plan,
)
from tests.support import make_user
from tests.test_edition_plan_api import auth

pytestmark = pytest.mark.slow
XC = "{http://www.w3.org/1999/xhtml}"


async def assert_problem(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code
    assert response.json()["request_id"] == response.headers["x-request-id"]


async def test_owned_edition_exports_deterministic_epub_twin(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    row = (
        (
            await session.execute(
                text(
                    "SELECT artifact_manifest, composition_plan FROM editions"
                    " WHERE id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": owner},
            )
        )
        .mappings()
        .one()
    )
    manifest = row["artifact_manifest"]
    plan = EditorialPlan.model_validate(row["composition_plan"]["editorial"])
    pinned = {
        str(one)
        for one in (
            await session.execute(
                text(
                    "SELECT v.item_id FROM edition_items ei"
                    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
                    " WHERE ei.edition_id = :e AND ei.user_id = :u"
                ),
                {"e": edition_id, "u": owner},
            )
        ).scalars()
    }
    await auth(client, session, owner)

    response = await client.get(f"/v1/editions/{edition_id}/epub")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/epub+zip"
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition and ".epub" in disposition
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-content-type-options"] == "nosniff"
    again = await client.get(f"/v1/editions/{edition_id}/epub")
    assert again.status_code == 200
    assert again.content == response.content
    assert re.search(r"the-daily-tea-\d{4}-\d{2}-\d{2}-no-\d+\.epub", disposition)

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.namelist()[0] == "mimetype"
        assert archive.read("mimetype") == b"application/epub+zip"
        assert set(archive.namelist()) == {
            "mimetype",
            "META-INF/container.xml",
            "OEBPS/content.opf",
            "OEBPS/edition.xhtml",
            "OEBPS/nav.xhtml",
        }
        assert archive.testzip() is None
        content = archive.read("OEBPS/edition.xhtml")
        document = ElementTree.fromstring(content)  # noqa: S314
        ElementTree.fromstring(archive.read("OEBPS/content.opf"))  # noqa: S314
        nav = ElementTree.fromstring(archive.read("OEBPS/nav.xhtml"))  # noqa: S314
        assert content.decode("utf-8").count("data:image") == 0
        assert manifest["manifest_digest"] in content.decode("utf-8")
        entries = [
            element.attrib["data-item-id"]
            for element in document.iter()
            if "data-item-id" in element.attrib
        ]
        assert entries == [item_id for item_id in linear_item_order(plan) if item_id in pinned]
        assert plan.edition_id == str(edition_id)
        assert plan.date.isoformat() in content.decode("utf-8")
        for item_id in entries:
            assert re.search(rf'data-item-id="{re.escape(item_id)}"', content.decode("utf-8"))
        assert not [element for element in document.iter() if element.tag == f"{XC}script"]
        assert nav.find(f".//{XC}nav") is not None

    stranger = await make_user(session)
    await auth(client, session, stranger)
    for target in (edition_id, uuid.uuid4()):
        await assert_problem(await client.get(f"/v1/editions/{target}/epub"), 404, "not_found")


async def test_epub_keeps_frozen_plugin_facts_when_current_source_plugin_changes(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    await auth(client, session, owner)
    before = await client.get(f"/v1/editions/{edition_id}/epub")
    assert before.status_code == 200, before.text
    await session.execute(
        text("UPDATE sources SET plugin_id = 'youtube' WHERE user_id = :u"), {"u": owner}
    )
    await session.commit()
    after = await client.get(f"/v1/editions/{edition_id}/epub")
    assert after.status_code == 200, after.text
    assert after.content == before.content
    snapshot = (
        await session.execute(
            text("SELECT source_snapshot FROM editions WHERE id = :e AND user_id = :u"),
            {"e": edition_id, "u": owner},
        )
    ).scalar_one()
    assert snapshot["alpha"]["plugin_id"] == "rss"


async def test_epub_refuses_missing_editorial_and_corrupt_manifest_without_foreign_leak(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    synthetic_id = uuid.uuid4()
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=simple_plan(synthetic_id),
        edition_id=synthetic_id,
    )
    await session.commit()
    await auth(client, session, owner)
    await assert_problem(
        await client.get(f"/v1/editions/{synthetic_id}/epub"),
        503,
        "edition_artifact_unavailable",
    )

    real_id, _ = await publish_edition(session, user_id=owner)
    tampered, _ = await clone_edition(
        session,
        source_edition_id=real_id,
        user_id=owner,
        paper_id=paper_id,
        number=77,
        invalid_digest=True,
    )
    await assert_problem(
        await client.get(f"/v1/editions/{tampered}/epub"),
        503,
        "edition_manifest_invalid",
    )

    stranger = await make_user(session)
    await auth(client, session, stranger)
    for target in (synthetic_id, tampered):
        await assert_problem(await client.get(f"/v1/editions/{target}/epub"), 404, "not_found")
