"""A stored plan predating a field removal is still served, not re-validated into a 500.

Split from `test_edition_plan_api.py` when the legacy-composer cutover added the stored-plan
compatibility case and the file's recorded size budget (295 lines) would have been exceeded.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.curated.contracts.common import SCHEMA_VERSION
from app.repositories.page_plans import EditionPagePlanRepo
from tests.compose_fixtures import seed_profile
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    """Mint a session the way login does: token digest in `sessions`, raw token on the jar."""
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


# A stored plan that still carries a field the current contract dropped.
STORED_PLAN: dict[str, object] = {
    "schema_version": "10",
    "edition_id": "stored",
    "frame_id": "a4",
    "pages": [
        {
            "n": 1,
            "role": "contents",
            "continued_on": "P9",
            "primitives": [
                {
                    "type": "text",
                    "role": "title",
                    "hard_edge": True,
                    "x_px": 0,
                    "y_px": 0,
                    "w_px": 100,
                    "h_px": 20,
                }
            ],
        }
    ],
}


async def test_the_plan_route_serves_a_plan_stored_before_a_field_was_removed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A frozen plan still answers 200, and the wire drops fields the reader never draws.

    The contract drops a field when nothing draws it any more, and `SCHEMA_VERSION` stays
    because a plan stored before that removal "validates and draws exactly as it did"
    (`contracts/page_plan.py`). The read must not re-validate the stored row into a 500
    (measured on the dev paper's edition No. 5: 477 primitives carried the removed
    `hard_edge` and 30 pages the removed `continued_on`). The reader wire projects both
    away (ADR-0197); the stored row keeps them as the judge/critic view.
    """
    user = await make_user(session)
    profile_id = await seed_profile(session, user_id=user)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb, '{}'::jsonb,"
            " 'curated/' || :v, 13, 'page-plan/13', '{}'::jsonb, 1, :u)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "d": NOW.date(),
            "now": NOW,
            "u": user,
            "v": SCHEMA_VERSION,
        },
    )
    await EditionPagePlanRepo(session, user_id=user).add(
        edition_id=edition_id, plans={"a4": STORED_PLAN}
    )
    await session.commit()
    await auth(client, session, user)

    response = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert response.status_code == 200, response.text
    body = response.json()
    # The envelope still names what it is, and the immutable read still answers with its ETag.
    assert body["edition_id"] == str(edition_id)
    assert body["frame_id"] == "a4"
    assert body["schema_version"] == STORED_PLAN["schema_version"]
    assert response.headers["ETag"]
    assert "private" in response.headers["cache-control"]
    page = body["page_plan"]["pages"][0]
    assert page["n"] == 1 and page["role"] == "contents"
    assert "continued_on" not in page, "a field the reader never reads is off the wire"
    assert "hard_edge" not in page["primitives"][0]
    stored = await EditionPagePlanRepo(session, user_id=user).read(
        edition_id=edition_id, frame_id="a4"
    )
    assert stored is not None
    judge = cast("dict[str, Any]", stored)
    assert judge["pages"][0]["continued_on"] == "P9", "the judge view keeps the stored field"
    assert judge["pages"][0]["primitives"][0]["hard_edge"] is True
