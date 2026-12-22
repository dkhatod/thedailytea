from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo
from tests.compose_fixtures import seed_profile
from tests.support import make_user
from tests.test_edition_plan_api import auth

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("version", ["curated/4", "curated/1"])
async def test_an_owned_edition_with_an_old_composition_version_stays_readable(
    client: httpx.AsyncClient, session: AsyncSession, version: str
) -> None:
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, :v, 13, 'page-plan/13', '{}'::jsonb, 1)"
        ),
        {"e": edition_id, "p": paper, "u": user, "d": NOW.date(), "now": NOW, "v": version},
    )
    await EditionPagePlanRepo(session, user_id=user).add(
        edition_id=edition_id,
        plans={
            "a4": {
                "schema_version": "13",
                "edition_id": str(edition_id),
                "frame_id": "a4",
                "pages": [],
            }
        },
    )
    await session.commit()
    await auth(client, session, user)
    for suffix in ("", "/plan", "/cuts"):
        response = await client.get(f"/v1/editions/{edition_id}{suffix}")
        assert response.status_code == 200, (suffix, response.text)

    stranger = await make_user(session)
    await auth(client, session, stranger)
    for suffix in ("", "/plan", "/cuts"):
        response = await client.get(f"/v1/editions/{edition_id}{suffix}")
        assert response.status_code == 404, (suffix, response.text)
        assert response.json()["code"] == "not_found"
