"""Identity reader responses served from manifest-bound stored wire rows."""

from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.curated.contracts.common import SCHEMA_VERSION
from app.repositories.page_plans import EditionPagePlanRepo
from app.services import edition_artifacts, reader_plan
from app.services.artifact_contract import PLAN_SCHEMA_VERSION, RENDERER_VERSION
from app.services.composer_record import CURRENT_VERSION
from tests.edition_manifest_fixtures import (
    clone_edition,
    expected_plan_slice,
    hand_plans,
    insert_synthetic_edition,
    publish_edition,
    raw_get,
    seed_paper,
    simple_plan,
)
from tests.manifest_rows import manifest_json
from tests.support import make_user
from tests.test_edition_plan_api import NOW, auth

pytestmark = pytest.mark.slow

PLAN_CACHE = "private, max-age=31536000, immutable"


def _etag(body: bytes) -> str:
    return '"' + hashlib.sha256(body).hexdigest() + '"'


async def _wire_rows(
    session: AsyncSession, edition_id: uuid.UUID, user_id: uuid.UUID
) -> dict[tuple[str, int], tuple[bytes, str]]:
    rows = (
        await session.execute(
            text(
                "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                " WHERE edition_id = :e AND user_id = :u"
            ),
            {"e": edition_id, "u": user_id},
        )
    ).mappings()
    return {
        (str(row["frame_id"]), int(row["page_n"])): (bytes(row["gzip"]), str(row["etag"]))
        for row in rows
    }


async def test_identity_representations_match_stored_wire_rows_and_projection(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    plans, expected = hand_plans(edition_id)
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plans["a4"],
        extra_plans={"phone": plans["phone"]},
        edition_id=edition_id,
        number=200,
    )
    await session.commit()
    await auth(client, session, owner)
    wires = await _wire_rows(session, edition_id, owner)
    for frame in ("a4", "phone"):
        for page in (None, 1, 2):
            page_n = 0 if page is None else page
            stored_gzip, stored_etag = wires[(frame, page_n)]
            page_plan = gzip.decompress(stored_gzip)
            assert page_plan == reader_plan.json_bytes(expected_plan_slice(expected[frame], page))
            assert stored_etag == _etag(stored_gzip)
            params: dict[str, str | int] = {"frame": frame}
            if page is not None:
                params["page"] = page

            status, headers, body = await raw_get(
                client,
                f"/v1/editions/{edition_id}/plan/wire",
                params={**params, "encoding": "identity"},
                headers={"accept-encoding": "identity"},
            )
            assert status == 200
            assert body == page_plan
            assert headers["etag"] == _etag(page_plan)
            assert headers["x-plan-encoding"] == "identity"
            assert headers.get("content-encoding") is None
            assert headers["cache-control"] == PLAN_CACHE
            assert headers["vary"] == "Accept-Encoding"

            envelope = reader_plan.plan_envelope_bytes(str(edition_id), frame, page_plan)
            assert json.loads(envelope) == {
                "edition_id": str(edition_id),
                "frame_id": frame,
                "schema_version": SCHEMA_VERSION,
                "page_plan": expected_plan_slice(expected[frame], page),
            }
            status, headers, body = await raw_get(
                client,
                f"/v1/editions/{edition_id}/plan",
                params=params,
                headers={"accept-encoding": "identity"},
            )
            assert status == 200
            assert body == envelope
            assert headers["etag"] == _etag(envelope)
            assert headers["cache-control"] == PLAN_CACHE
            assert headers["vary"] == "Accept-Encoding"

            status, headers, packed = await raw_get(
                client,
                f"/v1/editions/{edition_id}/plan",
                params=params,
                headers={"accept-encoding": "gzip"},
            )
            assert status == 200
            assert headers["content-encoding"] == "gzip"
            assert packed == reader_plan.gzip_bytes(envelope)
            assert headers["etag"] == _etag(packed)
            assert gzip.decompress(packed) == envelope

            for path, params_out, headers_in, tag in (
                (
                    f"/v1/editions/{edition_id}/plan/wire",
                    {**params, "encoding": "identity"},
                    {"accept-encoding": "identity"},
                    _etag(page_plan),
                ),
                (
                    f"/v1/editions/{edition_id}/plan",
                    params,
                    {"accept-encoding": "identity"},
                    _etag(envelope),
                ),
                (
                    f"/v1/editions/{edition_id}/plan",
                    params,
                    {"accept-encoding": "gzip"},
                    _etag(packed),
                ),
            ):
                for candidate in (tag, f"W/{tag}", f'"other", {tag}', "*"):
                    status, headers, empty = await raw_get(
                        client,
                        path,
                        params=params_out,
                        headers={**headers_in, "if-none-match": candidate},
                    )
                    assert status == 304, candidate
                    assert empty == b""
                    assert headers["etag"] == tag
                    assert headers["cache-control"] == PLAN_CACHE
                    assert headers["vary"] == "Accept-Encoding"


async def test_identity_reads_editions_and_stored_wire_rows_in_two_queries(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    await auth(client, session, owner)
    transport = cast("Any", client._transport)
    sync_engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    requests = (
        (
            f"/v1/editions/{edition_id}/plan/wire",
            {"frame": "a4", "encoding": "identity"},
        ),
        (
            f"/v1/editions/{edition_id}/plan/wire",
            {"frame": "a4", "page": 1, "encoding": "identity"},
        ),
        (f"/v1/editions/{edition_id}/plan", {"frame": "a4"}),
    )
    for path, params in requests:
        captured: list[str] = []

        def capture(
            conn: Any,
            cursor: Any,
            statement: str,
            parameters: Any,
            context: Any,
            executemany: Any,
            captured: list[str] = captured,
        ) -> None:
            lowered = statement.lower()
            if any(
                table in lowered
                for table in ("editions", "edition_plan_wire", "edition_page_plans")
            ):
                captured.append(statement)

        event.listen(sync_engine, "before_cursor_execute", capture)
        try:
            response = await client.get(
                path, params=params, headers={"accept-encoding": "identity"}
            )
        finally:
            event.remove(sync_engine, "before_cursor_execute", capture)
        assert response.status_code == 200, response.text
        assert len(captured) == 2, captured
        assert any("edition_plan_wire" in statement for statement in captured), captured
        assert not any("edition_page_plans" in statement for statement in captured), captured


async def test_identity_fails_typed_on_corrupt_or_truncated_wire_bytes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    corrupt_id = uuid.uuid4()
    corrupt_bytes = b"not-a-gzip-stream"
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=simple_plan(corrupt_id),
        edition_id=corrupt_id,
        number=201,
        mutate_wires=lambda wires: wires["a4"].__setitem__(
            1,
            reader_plan.PlanWire(gzip=corrupt_bytes, etag=reader_plan.etag_for(corrupt_bytes)),
        ),
    )
    truncated_id = uuid.uuid4()
    plan = simple_plan(truncated_id)
    truncated = reader_plan.wire_artifacts(plan)[1].gzip[:-4]
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        edition_id=truncated_id,
        number=202,
        mutate_wires=lambda wires: wires["a4"].__setitem__(
            1, reader_plan.PlanWire(gzip=truncated, etag=reader_plan.etag_for(truncated))
        ),
    )
    await session.commit()
    await auth(client, session, owner)
    for edition_id in (corrupt_id, truncated_id):
        for path, params, headers in (
            (
                f"/v1/editions/{edition_id}/plan/wire",
                {"frame": "a4", "page": 1, "encoding": "identity"},
                {"accept-encoding": "identity"},
            ),
            (
                f"/v1/editions/{edition_id}/plan",
                {"frame": "a4", "page": 1},
                {"accept-encoding": "identity"},
            ),
            (
                f"/v1/editions/{edition_id}/plan",
                {"frame": "a4", "page": 1},
                {"accept-encoding": "gzip"},
            ),
        ):
            response = await client.get(path, params=params, headers=headers)
            assert response.status_code == 503, (path, response.text)
            assert response.headers["content-type"].startswith("application/problem+json")
            assert response.json()["code"] == "edition_artifact_unavailable"
            assert "immutable" not in response.headers.get("cache-control", "")
        full = await client.get(
            f"/v1/editions/{edition_id}/plan/wire",
            params={"frame": "a4", "encoding": "identity"},
            headers={"accept-encoding": "identity"},
        )
        assert full.status_code == 200, full.text


async def test_identity_decompress_is_bounded_by_inflated_bytes(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    await auth(client, session, owner)
    status, _headers, expected = await raw_get(
        client,
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "identity"},
        headers={"accept-encoding": "identity"},
    )
    assert status == 200
    monkeypatch.setattr(edition_artifacts, "MAX_IDENTITY_BYTES", len(expected) - 1, raising=False)
    for path, params in (
        (f"/v1/editions/{edition_id}/plan/wire", {"frame": "a4", "encoding": "identity"}),
        (f"/v1/editions/{edition_id}/plan", {"frame": "a4"}),
    ):
        response = await client.get(path, params=params, headers={"accept-encoding": "identity"})
        assert response.status_code == 503, response.text
        assert response.json()["code"] == "edition_artifact_unavailable"
    gzip_wire = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert gzip_wire.status_code == 200
    monkeypatch.setattr(edition_artifacts, "MAX_IDENTITY_BYTES", len(expected), raising=False)
    status, _headers, body = await raw_get(
        client,
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "identity"},
        headers={"accept-encoding": "identity"},
    )
    assert status == 200
    assert body == expected


async def test_tampered_missing_identity_wire_is_503_and_foreign_is_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)

    async def add_edition(number: int, mutate_wires: Any = None) -> uuid.UUID:
        edition_id = uuid.uuid4()
        await insert_synthetic_edition(
            session,
            user_id=owner,
            paper_id=paper_id,
            plan=simple_plan(edition_id),
            edition_id=edition_id,
            number=number,
            mutate_wires=mutate_wires,
        )
        return edition_id

    source_id = await add_edition(209)
    other_digest = "sha256:" + hashlib.sha256(b"other").hexdigest()

    def tamper_wire_descriptor(manifest: dict[str, Any]) -> None:
        for part in manifest["parts"]:
            if part.get("role") == "wire" and part.get("frame") == "a4" and part.get("page_n") == 0:
                part["digest"] = other_digest

    tampered_bytes_id, _ = await clone_edition(
        session,
        source_edition_id=source_id,
        user_id=owner,
        paper_id=paper_id,
        number=210,
        mutate_manifest=tamper_wire_descriptor,
    )

    def wrong_etag(wires: dict[str, dict[int, reader_plan.PlanWire]]) -> None:
        artifact = wires["a4"][0]
        wires["a4"][0] = reader_plan.PlanWire(
            gzip=artifact.gzip, etag=reader_plan.etag_for(b"other")
        )

    tampered_etag_id = await add_edition(211, mutate_wires=wrong_etag)
    missing_id = await add_edition(212)
    clean_id = await add_edition(213)
    await session.execute(
        text("DELETE FROM edition_plan_wire WHERE edition_id = :e AND user_id = :u"),
        {"e": missing_id, "u": owner},
    )
    await session.commit()
    await auth(client, session, owner)
    for edition_id in (tampered_bytes_id, tampered_etag_id):
        for path, params in (
            (f"/v1/editions/{edition_id}/plan/wire", {"frame": "a4", "encoding": "identity"}),
            (f"/v1/editions/{edition_id}/plan", {"frame": "a4"}),
        ):
            response = await client.get(
                path, params=params, headers={"accept-encoding": "identity"}
            )
            assert response.status_code == 503, (edition_id, path, response.text)
            assert response.headers["content-type"].startswith("application/problem+json")
            assert response.json()["code"] == "edition_artifact_unavailable"
            assert "immutable" not in response.headers.get("cache-control", "")
        intact = await client.get(
            f"/v1/editions/{edition_id}/plan/wire",
            params={"frame": "a4", "page": 1, "encoding": "identity"},
            headers={"accept-encoding": "identity"},
        )
        assert intact.status_code == 200, intact.text
    for path, params in (
        (f"/v1/editions/{missing_id}/plan/wire", {"frame": "a4", "encoding": "identity"}),
        (
            f"/v1/editions/{missing_id}/plan/wire",
            {"frame": "a4", "page": 1, "encoding": "identity"},
        ),
        (f"/v1/editions/{missing_id}/plan", {"frame": "a4"}),
    ):
        response = await client.get(path, params=params, headers={"accept-encoding": "identity"})
        assert response.status_code == 503, (missing_id, path, response.text)
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.json()["code"] == "edition_artifact_unavailable"
        assert "immutable" not in response.headers.get("cache-control", "")
    for path in (f"/v1/editions/{clean_id}/plan/wire", f"/v1/editions/{clean_id}/plan"):
        suffix = {"encoding": "identity"} if path.endswith("/wire") else {}
        for params, expected in (
            ({"frame": "tall"}, 404),
            ({"frame": "a4", "page": 999}, 404),
            ({"frame": "a4", "page": 1}, 200),
        ):
            response = await client.get(
                path,
                params={**params, **suffix},
                headers={"accept-encoding": "identity"},
            )
            assert response.status_code == expected, (path, params, response.text)
    await auth(client, session, stranger)
    for path in (f"/v1/editions/{clean_id}/plan/wire", f"/v1/editions/{clean_id}/plan"):
        suffix = {"encoding": "identity"} if path.endswith("/wire") else {}
        response = await client.get(
            path,
            params={"frame": "a4", "page": 1, **suffix},
            headers={"accept-encoding": "identity"},
        )
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"


async def test_identity_rejects_unbound_wire_rows_and_serves_plan_only_manifests(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    unbound_id, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=220,
        mutate_manifest=lambda manifest: manifest.__setitem__(
            "parts", [part for part in manifest["parts"] if part.get("role") != "wire"]
        ),
    )
    plan_only_id = uuid.uuid4()
    plan = simple_plan(plan_only_id)
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, :n, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb, '{}'::jsonb,"
            " :version, :schema, :renderer, CAST(:m AS jsonb), 1, :u)"
        ),
        {
            "e": plan_only_id,
            "p": paper_id,
            "n": 221,
            "d": NOW.date(),
            "now": NOW,
            "u": owner,
            "version": CURRENT_VERSION,
            "schema": PLAN_SCHEMA_VERSION,
            "renderer": RENDERER_VERSION,
            "m": manifest_json(
                edition_id=plan_only_id,
                paper_id=paper_id,
                number=221,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version=CURRENT_VERSION,
                plan_schema_version=PLAN_SCHEMA_VERSION,
                renderer_version=RENDERER_VERSION,
                page_plans={"a4": plan},
            ),
        },
    )
    await EditionPagePlanRepo(session, user_id=owner).add(
        edition_id=plan_only_id, plans={"a4": plan}
    )
    await session.commit()
    await auth(client, session, owner)
    for path, params in (
        (f"/v1/editions/{unbound_id}/plan/wire", {"frame": "a4", "encoding": "identity"}),
        (f"/v1/editions/{unbound_id}/plan", {"frame": "a4"}),
    ):
        response = await client.get(path, params=params, headers={"accept-encoding": "identity"})
        assert response.status_code == 503, response.text
        assert response.json()["code"] == "edition_manifest_invalid"
    expected = reader_plan.wire_body(plan, None)
    status, headers, body = await raw_get(
        client,
        f"/v1/editions/{plan_only_id}/plan/wire",
        params={"frame": "a4", "encoding": "identity"},
        headers={"accept-encoding": "identity"},
    )
    assert status == 200
    assert body == expected
    assert headers["etag"] == _etag(expected)
    envelope = reader_plan.plan_envelope_bytes(str(plan_only_id), "a4", expected)
    status, headers, body = await raw_get(
        client,
        f"/v1/editions/{plan_only_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert status == 200
    assert body == envelope
    assert headers["etag"] == _etag(envelope)
    gzip_missing = await client.get(
        f"/v1/editions/{plan_only_id}/plan/wire", params={"frame": "a4"}
    )
    assert gzip_missing.status_code == 404


async def test_plan_envelope_schema_version_comes_from_the_page_plan_bytes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    plan = simple_plan(edition_id)
    plan["schema_version"] = "10"
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        edition_id=edition_id,
        number=230,
    )
    await session.commit()
    await auth(client, session, owner)
    page_plan = reader_plan.wire_body(plan, None)
    envelope = reader_plan.plan_envelope_bytes(str(edition_id), "a4", page_plan)
    assert json.loads(envelope)["schema_version"] == "10"
    status, headers, body = await raw_get(
        client,
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert status == 200
    assert body == envelope
    assert headers["etag"] == _etag(body)
