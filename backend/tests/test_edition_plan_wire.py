"""The page-plan wire the reader fetches: projected, split per page, precompressed.

The stored plan stays the judge/critic artifact (`edition_page_plans.page_plan`);
the reader wire carries only the reader's fields, one page at a time, and the
gzip bytes + strong ETag are computed at publish and served from
`edition_plan_wire` with no per-request compression (ADR-0197).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo
from app.services import reader_plan
from app.services.composer_record import CURRENT_VERSION
from app.services.edition_plans import page_plan as stored_plan
from tests.compose_fixtures import seed_profile
from tests.manifest_rows import manifest_json
from tests.support import make_user
from tests.test_edition_plan_api import NOW, auth, composed_edition

pytestmark = pytest.mark.slow

PLAN_CACHE = "private, max-age=31536000, immutable"


async def _items_snapshot(session: AsyncSession, edition_id: uuid.UUID) -> list[tuple]:
    rows = await session.execute(
        text(
            "SELECT id, rundown_group AS section_key, position, item_version_id FROM edition_items"
            " WHERE edition_id = :e ORDER BY id"
        ),
        {"e": edition_id},
    )
    return [tuple(row) for row in rows.all()]


async def test_the_plan_route_serves_the_reader_projection(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    response = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert response.status_code == 200, response.text
    assert response.headers.get("content-encoding") is None
    assert "accept-encoding" in response.headers.get("vary", "").lower()
    plan = response.json()["page_plan"]
    assert set(plan) == set(reader_plan.READER_PLAN_FIELDS)
    assert plan["page_count"] == len(plan["pages"]) >= 1
    for dropped in reader_plan.DROPPED_PLAN_FIELDS:
        assert dropped not in plan, f"the reader wire leaked the judge field {dropped!r}"
    for page in plan["pages"]:
        assert set(page) <= set(reader_plan.READER_PAGE_FIELDS)
        for dropped in reader_plan.DROPPED_PAGE_FIELDS:
            assert dropped not in page
        for primitive in page["primitives"]:
            assert set(primitive) <= set(reader_plan.READER_PRIMITIVE_FIELDS)
    assert response.headers["etag"] == reader_plan.etag_for(response.content)
    assert response.headers["cache-control"] == PLAN_CACHE

    # The judge/critic view is still the stored row, with its provenance and ledger.
    stored = await stored_plan(session, user_id=user, edition_id=edition_id, frame_id="a4")
    assert stored is not None
    assert "provenance" in stored and "ledger" in stored and "findings" in stored

    unchanged = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert unchanged.status_code == 200
    not_modified = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity", "if-none-match": response.headers["etag"]},
    )
    assert not_modified.status_code == 304
    assert not_modified.content == b""
    assert not_modified.headers["etag"] == response.headers["etag"]
    assert not_modified.headers["cache-control"] == PLAN_CACHE
    assert "accept-encoding" in not_modified.headers.get("vary", "").lower()


async def test_the_plan_route_answers_one_page_when_asked(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    full = (await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})).json()[
        "page_plan"
    ]
    total = full["page_count"]
    for page_n in (1, total):
        response = await client.get(
            f"/v1/editions/{edition_id}/plan", params={"frame": "a4", "page": page_n}
        )
        assert response.status_code == 200, response.text
        sliced = response.json()["page_plan"]
        assert [page["n"] for page in sliced["pages"]] == [page_n]
        assert sliced["page_count"] == total
        assert sliced["pages"] == [page for page in full["pages"] if page["n"] == page_n]
        assert sliced.get("reading_order", []) == [
            ref for ref in full.get("reading_order", []) if ref["page_n"] == page_n
        ]
        for key in ("schema_version", "edition_id", "frame_id", "palette", "native_face"):
            assert sliced.get(key) == full.get(key)

    missing = await client.get(
        f"/v1/editions/{edition_id}/plan", params={"frame": "a4", "page": 999}
    )
    assert missing.status_code == 404


async def test_the_plan_honours_accept_encoding_q_values(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """RFC 9110 precedence: explicit `gzip;q=0` beats `*`; absent header is identity.

    The direct plan route owns its coding, so a client that refuses gzip gets the identity
    bytes with the identity strong ETag — not compressed by the route, and not re-compressed
    by the API's gzip middleware either.
    """
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)
    url = f"/v1/editions/{edition_id}/plan"

    identity = await client.get(
        url, params={"frame": "a4"}, headers={"accept-encoding": "identity"}
    )
    assert identity.status_code == 200, identity.text
    assert identity.headers.get("content-encoding") is None
    identity_etag = '"' + hashlib.sha256(identity.content).hexdigest() + '"'
    assert identity.headers["etag"] == identity_etag
    packed_bytes = gzip.compress(identity.content, compresslevel=9, mtime=0)
    packed_etag = '"' + hashlib.sha256(packed_bytes).hexdigest() + '"'

    refused_headers = (
        "gzip;q=0, identity",
        "gzip;q=0, *",
        "gzip;q=0x1",
        "gzip;q=.5",
        "gzip;q=0.1234",
        "gzip;q=1.001",
        "gzip;q=2",
    )
    for header in refused_headers:
        answer = await client.get(url, params={"frame": "a4"}, headers={"accept-encoding": header})
        assert answer.status_code == 200, header
        assert answer.headers.get("content-encoding") is None, header
        assert answer.headers["etag"] == identity_etag, header
        assert answer.content == identity.content, header
        assert "accept-encoding" in answer.headers.get("vary", "").lower(), header

    accepted_headers = (
        "*",
        "GZIP",
        "*;q=0, gzip;q=0.5",
        "gzip;q=0.5",
        "gzip;q=0.123",
        "gzip;q=1",
        "gzip;q=1.000",
    )
    for header in accepted_headers:
        answer = await client.get(url, params={"frame": "a4"}, headers={"accept-encoding": header})
        assert answer.status_code == 200, header
        assert answer.headers.get("content-encoding") == "gzip", header
        assert answer.headers["etag"] == packed_etag, header
        assert answer.content == identity.content, header
        assert answer.headers["etag"] != identity_etag, header

    absent_request = client.build_request("GET", url, params={"frame": "a4"})
    absent_request.headers.pop("accept-encoding", None)
    absent = await client.send(absent_request)
    assert absent.status_code == 200, absent.text
    assert absent.headers.get("content-encoding") is None
    assert absent.headers["etag"] == identity_etag
    assert absent.content == identity.content

    # A 304 stays bodiless and keeps the identity tag when gzip is refused by q-value.
    conditional = await client.get(
        url,
        params={"frame": "a4"},
        headers={"accept-encoding": "gzip;q=0, identity", "if-none-match": identity_etag},
    )
    assert conditional.status_code == 304
    assert conditional.content == b""
    assert conditional.headers.get("content-encoding") is None
    assert conditional.headers["etag"] == identity_etag
    other_coding = await client.get(
        url,
        params={"frame": "a4"},
        headers={"accept-encoding": "gzip;q=0, identity", "if-none-match": packed_etag},
    )
    assert other_coding.status_code == 200
    assert other_coding.headers.get("content-encoding") is None
    assert other_coding.content == identity.content


async def test_the_wire_route_serves_precompressed_bytes_and_304(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    for params in ({"frame": "a4"}, {"frame": "a4", "page": 1}):
        envelope = await client.get(
            f"/v1/editions/{edition_id}/plan",
            params=params,
            headers={"accept-encoding": "identity"},
        )
        assert envelope.status_code == 200
        page_plan = envelope.json()["page_plan"]
        identity = await client.get(
            f"/v1/editions/{edition_id}/plan/wire",
            params={**params, "encoding": "identity"},
            headers={"accept-encoding": "identity"},
        )
        assert identity.status_code == 200, identity.text
        assert identity.headers["x-plan-encoding"] == "identity"
        assert identity.headers.get("content-encoding") is None
        assert identity.headers["cache-control"] == PLAN_CACHE
        assert "accept-encoding" in identity.headers.get("vary", "").lower()
        assert identity.headers["etag"] == '"' + hashlib.sha256(identity.content).hexdigest() + '"'
        assert json.loads(identity.content) == page_plan
        assert identity.headers["etag"] != envelope.headers["etag"]

        response = await client.get(f"/v1/editions/{edition_id}/plan/wire", params=params)
        assert response.status_code == 200, response.text
        assert response.headers["x-plan-encoding"] == "gzip"
        assert response.headers["content-type"] == "application/gzip"
        assert response.headers.get("content-encoding") is None, "stored bytes cross untouched"
        assert response.headers["cache-control"] == PLAN_CACHE
        assert "accept-encoding" in response.headers.get("vary", "").lower()
        assert response.headers["etag"] == '"' + hashlib.sha256(response.content).hexdigest() + '"'
        assert gzip.decompress(response.content) == identity.content
        assert response.headers["etag"] != identity.headers["etag"], "strong per coding"
        assert len(response.content) < len(identity.content)

        for version in (response, identity):
            etag = version.headers["etag"]
            for if_none_match in (etag, f"W/{etag}", f'"other", {etag}', "*"):
                not_modified = await client.get(
                    f"/v1/editions/{edition_id}/plan/wire",
                    params={**params, "encoding": version.headers["x-plan-encoding"]},
                    headers={"accept-encoding": "identity", "if-none-match": if_none_match},
                )
                assert not_modified.status_code == 304, if_none_match
                assert not_modified.content == b""
                assert not_modified.headers["etag"] == etag
                assert not_modified.headers["cache-control"] == PLAN_CACHE
                assert "accept-encoding" in not_modified.headers.get("vary", "").lower()

        # The gzip tag names the gzip bytes alone: an identity conditional is served the JSON.
        other_coding = await client.get(
            f"/v1/editions/{edition_id}/plan/wire",
            params={**params, "encoding": "identity"},
            headers={"accept-encoding": "identity", "if-none-match": response.headers["etag"]},
        )
        assert other_coding.status_code == 200
        assert other_coding.content == identity.content


async def test_the_wire_identity_branch_is_never_gzipped_by_middleware(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A direct API client asking for identity gets identity bytes, whatever it accepts.

    `encoding=identity` names the representation: middleware compression must not send
    gzip-coded bytes under the identity strong ETag (RFC 9110 §8.8.3.3), and the stored
    gzip wire keeps its `application/gzip` bytes and tag when the client accepts gzip.
    """
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    canonical = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "identity"},
        headers={"accept-encoding": "identity"},
    )
    assert canonical.status_code == 200, canonical.text
    asked_identity = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "identity"},
        headers={"accept-encoding": "gzip"},
    )
    assert asked_identity.status_code == 200, asked_identity.text
    assert asked_identity.headers.get("content-encoding") is None, "identity stays identity"
    assert asked_identity.headers["x-plan-encoding"] == "identity"
    assert asked_identity.content == canonical.content
    assert json.loads(asked_identity.content)
    assert asked_identity.headers["etag"] == (
        '"' + hashlib.sha256(asked_identity.content).hexdigest() + '"'
    )
    assert asked_identity.headers["etag"] == canonical.headers["etag"]

    stored = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "gzip"},
        headers={"accept-encoding": "gzip"},
    )
    assert stored.status_code == 200, stored.text
    assert stored.headers["x-plan-encoding"] == "gzip"
    assert stored.headers["content-type"] == "application/gzip"
    assert stored.headers.get("content-encoding") is None
    assert stored.headers["etag"] == '"' + hashlib.sha256(stored.content).hexdigest() + '"'
    assert gzip.decompress(stored.content) == canonical.content


async def test_identity_reads_name_accept_encoding_in_vary_once(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Starlette's gzip responder appends Vary again; one token is the HTTP answer."""
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)

    for url, params in (
        (f"/v1/editions/{edition_id}", {}),
        (f"/v1/editions/{edition_id}/plan", {"frame": "a4"}),
        (f"/v1/editions/{edition_id}/plan/wire", {"frame": "a4", "encoding": "identity"}),
    ):
        response = await client.get(url, params=params, headers={"accept-encoding": "identity"})
        assert response.status_code == 200, (url, response.text)
        assert response.headers.get("vary") == "Accept-Encoding", url


async def test_publish_stores_the_wire_artifacts_and_leaves_edition_items_alone(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await auth(client, session, user)
    before = await _items_snapshot(session, edition_id)
    assert before, "the edition prints its items"

    rows = (
        await session.execute(
            text(
                "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                " WHERE edition_id = :e ORDER BY frame_id, page_n"
            ),
            {"e": edition_id},
        )
    ).all()
    assert rows, "publish stored the precompressed wire bytes"
    plans = (
        await session.execute(
            text(
                "SELECT frame_id, page_plan FROM edition_page_plans"
                " WHERE edition_id = :e ORDER BY frame_id"
            ),
            {"e": edition_id},
        )
    ).all()
    expected = sum(1 + len(plan["pages"]) for _, plan in plans)
    assert len(rows) == expected
    for _frame_id, page_n, packed, etag in rows:
        assert packed and gzip.decompress(bytes(packed))
        assert etag == '"' + hashlib.sha256(bytes(packed)).hexdigest() + '"'
        assert page_n == 0 or page_n >= 1

    for params in ({"frame": "a4"}, {"frame": "a4", "page": 1}):
        assert (
            await client.get(f"/v1/editions/{edition_id}/plan", params=params)
        ).status_code == 200
        assert (
            await client.get(f"/v1/editions/{edition_id}/plan/wire", params=params)
        ).status_code == 200
    assert await _items_snapshot(session, edition_id) == before, (
        "reading the page plan changed edition_items"
    )


async def test_another_readers_wire_slice_is_a_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=owner)
    await auth(client, session, stranger)
    for path in (
        f"/v1/editions/{edition_id}/plan",
        f"/v1/editions/{edition_id}/plan/wire",
    ):
        response = await client.get(path, params={"frame": "a4", "page": 1})
        assert response.status_code == 404


async def test_a_wire_row_is_required_without_an_on_demand_fallback(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=owner)
    await session.execute(
        text("DELETE FROM edition_plan_wire WHERE edition_id = :e"), {"e": edition_id}
    )
    await session.commit()

    params = {"frame": "a4", "page": 1}
    await auth(client, session, owner)
    missing = await client.get(f"/v1/editions/{edition_id}/plan/wire", params=params)
    assert missing.status_code == 503
    assert missing.headers["content-type"].startswith("application/problem+json")
    assert missing.json()["code"] == "edition_artifact_unavailable"
    assert missing.json()["request_id"] == missing.headers["x-request-id"]
    assert "immutable" not in missing.headers.get("cache-control", "")

    await auth(client, session, stranger)
    for encoding in ("gzip", "identity"):
        other = await client.get(
            f"/v1/editions/{edition_id}/plan/wire", params={**params, "encoding": encoding}
        )
        assert other.status_code == 404
        assert other.json()["code"] == "not_found"


# A stored plan that still carries fields the current contract dropped.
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
    """A frozen plan still answers 200; the wire drops fields the reader never draws.

    The contract drops a field when nothing draws it any more, and SCHEMA_VERSION stays
    because a plan stored before that removal "validates and draws exactly as it did"
    (contracts/page_plan.py). The read must not re-validate the stored row into a 500
    (measured on the dev paper's edition No. 5: 477 primitives carried the removed
    hard_edge and 30 pages the removed continued_on). The reader wire projects both away
    (ADR-0197); the stored row keeps them as the judge/critic view.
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
            " :version, 13, 'page-plan/13', CAST(:m AS jsonb), 1, :u)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "d": NOW.date(),
            "now": NOW,
            "u": user,
            "version": CURRENT_VERSION,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile_id,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version=CURRENT_VERSION,
                plan_schema_version=13,
                renderer_version="page-plan/13",
                page_plans={"a4": STORED_PLAN},
            ),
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
