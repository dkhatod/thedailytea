"""The page-plan route and the job's structured reason (ADR-0089 §6, step 5 task 5).

Two doors the reader needs: the plan it draws, and the reason a curated paper failed. Both
are user-scoped reads — another reader's edition answers 404, never 403 — and both carry a
typed shape, so `openapi.json` describes them (`make docs-openapi`, `make docs-drift`).
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.curated.contracts.common import SCHEMA_VERSION
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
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


def payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def composed_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    composer: str = "curated",
    open_at: str | None = None,
) -> tuple[uuid.UUID, uuid.UUID]:
    """A paper with three feed entries, composed and committed. Returns (edition, profile)."""
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await session.execute(
        text("UPDATE profiles SET composer = :c WHERE id = :p"),
        {"c": composer, "p": profile_id},
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    for index in range(3):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW - timedelta(hours=index),
            payload={**payload(title), **({"open_at": open_at} if open_at else {})},
        )
    await session.flush()
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition_id, profile_id


async def test_the_plan_route_returns_one_frame_of_a_curated_edition(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader's sheet: the envelope names the frame, and the plan is the contract's own."""
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["edition_id"] == str(edition_id)
    assert body["frame_id"] == "a4"
    assert body["schema_version"] == SCHEMA_VERSION
    plan = body["page_plan"]
    assert plan["schema_version"] == SCHEMA_VERSION
    assert plan["provenance"]["engine"] == "curated"
    assert plan["pages"], "a plan with no page is not a plan"
    assert response.headers["ETag"], "an immutable read answers with an ETag"
    assert "private" in response.headers["cache-control"]

    phone = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "phone"})
    assert phone.status_code == 200
    assert phone.json()["page_plan"]["frame_id"] == "phone"


async def test_a_curated_edition_projects_the_story_destination_without_its_body(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user, open_at="source")
    await auth(client, session, user)

    response = await client.get(f"/v1/editions/{edition_id}")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert items and all(item["open_at"] == "source" for item in items)
    assert all(not item.get("body") for item in items)


async def test_a_curated_edition_detail_holds_no_item_body(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A curated edition's detail is metadata plus what opens an article — never the text.

    The plan draws the page, so the detail has no body to draw. Measured on the live dev paper:
    the unfiltered read was 27.8 MB for 283 items and the database dropped the connection while
    streaming it (`consuming input failed: SSL connection has been closed unexpectedly`). The
    article view fetches one item when a title is opened (`/v1/item-versions/{id}`), which is
    where the text belongs.
    """
    user = await make_user(session)
    edition_id, _profile = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(f"/v1/editions/{edition_id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["items"], "the edition prints items"
    for entry in body["items"]:
        assert entry.get("body") is None, "a curated detail carries no item body"
        assert entry.get("summary") is None, "and no excerpt either"
    assert len(response.content) < 200_000, f"{len(response.content)} bytes for a small edition"
    # The text is still reachable the way the reader opens a story.
    version_id = body["items"][0]["item_version_id"]
    story = await client.get(f"/v1/item-versions/{version_id}")
    assert story.status_code == 200
    assert story.json()["payload"], "the one item's payload is served on open"


async def test_a_curated_edition_detail_sends_no_legacy_placement_or_facets(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The plan places every item, so the row carries no legacy placement and no facets.

    Measured on the dev paper's edition No. 3: 14 null placement fields per row were 115 KB of
    335 KB, and `facets` 75 KB more. The reader draws `reasons`, so they stay.
    """
    user = await make_user(session)
    edition_id, _profile = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    body = (await client.get(f"/v1/editions/{edition_id}")).json()
    legacy = {
        "page", "row", "col", "col_span", "row_span", "block_key", "role", "part", "parts",
        "continues_on_page", "continued_from_page", "block_start", "block_end", "lines",
        "display", "facets",
    }  # fmt: skip
    for entry in body["items"]:
        assert not legacy & entry.keys(), legacy & entry.keys()
        assert entry["reasons"], "the reader draws the reasons"
    # Another reader's edition is still a 404.
    other = await make_user(session)
    await auth(client, session, other)
    assert (await client.get(f"/v1/editions/{edition_id}")).status_code == 404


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
    """A frozen plan is served as it was stored, not re-validated into a 500.

    The contract drops a field when nothing draws it any more, and `SCHEMA_VERSION` stays
    because a plan stored before that removal "validates and draws exactly as it did"
    (`contracts/page_plan.py`). The read must keep that promise: the stored plan is the
    immutable artifact the reader draws (ADR-0089 §6), so a field the current contract no
    longer names is still the reader's to ignore, never a failure. Measured on the dev
    paper's edition No. 5: 477 primitives carried the removed `hard_edge` and 30 pages the
    removed `continued_on`, so the plan read answered 500 and the reader drew nothing.
    """
    user = await make_user(session)
    profile_id = await seed_profile(session, user_id=user)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', 'ready', '{}'::jsonb, '{}'::jsonb,"
            " 'curated/10', :u)"
        ),
        {"e": edition_id, "p": profile_id, "d": NOW.date(), "now": NOW, "u": user},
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
    assert page["continued_on"] == "P9", "the stored page field survives the read"
    assert page["primitives"][0]["hard_edge"] is True, "and so does the primitive's"


async def test_the_plan_route_defaults_to_the_edition_frame(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A caller that names no frame gets the edition's own sheet (a4), not a 422."""
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)
    response = await client.get(f"/v1/editions/{edition_id}/plan")
    assert response.status_code == 200
    assert response.json()["frame_id"] == "a4"


async def test_another_readers_edition_has_no_plan(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Scoping: the owner's plan is invisible to another reader, and the answer is 404."""
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=owner)
    await auth(client, session, stranger)
    response = await client.get(f"/v1/editions/{edition_id}/plan")
    assert response.status_code == 404


async def test_a_frame_that_was_never_composed_is_a_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)
    response = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "no-frame"})
    assert response.status_code == 404


async def test_a_legacy_flagged_paper_serves_the_curated_plan(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """`profiles.composer` is inert until S3 drops it: a legacy flag composes curated."""
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user, composer="legacy")
    await auth(client, session, user)
    response = await client.get(f"/v1/editions/{edition_id}/plan")
    assert response.status_code == 200, response.text


async def test_the_plan_route_needs_a_session(client: httpx.AsyncClient) -> None:
    response = await client.get(f"/v1/editions/{uuid.uuid4()}/plan")
    assert response.status_code == 401


@pytest.mark.parametrize("version", ["4", "curated/1"])
async def test_an_edition_an_older_composer_wrote_is_a_plain_404(
    client: httpx.AsyncClient, session: AsyncSession, version: str
) -> None:
    """Owner decision 4 (ADR-0088 amendment 38): no unsupported_edition contract.

    A stored edition the current reader cannot render answers the same plain 404 as
    an unknown id — detail, plan and cuts alike — so there is no probe and no second
    error shape to keep.
    """
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await session.execute(
        text("UPDATE editions SET composer_version = :v WHERE id = :e"),
        {"v": version, "e": edition_id},
    )
    await session.commit()
    await auth(client, session, user)
    for suffix in ("", "/plan", "/cuts"):
        response = await client.get(f"/v1/editions/{edition_id}{suffix}")
        assert response.status_code == 404, (suffix, response.text)
        assert response.json()["code"] == "not_found", response.text


async def test_a_failed_job_reports_its_structured_reason(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader learns why a curated paper failed, not only that it did."""
    user = await make_user(session)
    await auth(client, session, user)
    profile_id = await seed_profile(session, user_id=user)
    reason = {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "flow"},
    }
    job_id = await session.scalar(
        text(
            "INSERT INTO jobs (user_id, kind, state, payload, last_error, result)"
            " VALUES (:u, 'compose', 'failed', CAST(:payload AS jsonb), 'curated-failed',"
            " CAST(:result AS jsonb)) RETURNING id"
        ),
        {
            "u": user,
            "payload": json.dumps({"profile_id": str(profile_id)}),
            "result": json.dumps({"reason": reason}),
        },
    )
    await session.commit()

    response = await client.get(f"/v1/jobs/{job_id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "failed"
    assert body["error"] == "curated-failed"
    assert body["reason"] == reason


async def test_a_job_that_states_no_reason_reports_none(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Negative control: a legacy failure has a code and no structured reason."""
    user = await make_user(session)
    await auth(client, session, user)
    profile_id = await seed_profile(session, user_id=user)
    job_id = await session.scalar(
        text(
            "INSERT INTO jobs (user_id, kind, state, payload, last_error)"
            " VALUES (:u, 'compose', 'failed', CAST(:payload AS jsonb), 'compose_failed')"
            " RETURNING id"
        ),
        {"u": user, "payload": json.dumps({"profile_id": str(profile_id)})},
    )
    await session.commit()
    body = (await client.get(f"/v1/jobs/{job_id}")).json()
    assert body["error"] == "compose_failed"
    assert body["reason"] is None
