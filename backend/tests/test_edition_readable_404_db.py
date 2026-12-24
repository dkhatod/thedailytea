from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo
from tests.compose_fixtures import seed_profile
from tests.manifest_rows import manifest_json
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
    plan = {
        "schema_version": "14",
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "pages": [],
    }
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, :v, 14, 'page-plan/14', CAST(:m AS jsonb), 1)"
        ),
        {
            "e": edition_id,
            "p": paper,
            "u": user,
            "d": NOW.date(),
            "now": NOW,
            "v": version,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=paper,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version=version,
                plan_schema_version=14,
                renderer_version="page-plan/14",
                page_plans={"a4": plan},
            ),
        },
    )
    await EditionPagePlanRepo(session, user_id=user).add(
        edition_id=edition_id,
        plans={"a4": plan},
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
