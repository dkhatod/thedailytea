"""Creating and listing papers: POST and GET /v1/profiles, and the default paper.

The service-level cases at the end live here because creating a paper is the act
they falsify: the composer a new paper starts on, the NUL-byte class Postgres
refuses to store, and the per-user limit.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import reader

pytestmark = pytest.mark.slow


async def test_create_paper_route_and_list(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D3: POST /v1/profiles creates a real second paper; the list
    shows both oldest-first; the new paper starts empty."""
    await reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    created = await client.post("/v1/profiles", json={"name": "  Second paper  "})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Second paper"
    assert body["id"] != default["id"]

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"], body["id"]]
    sources = await client.get(f"/v1/profiles/{body['id']}/sources")
    assert sources.status_code == 200
    assert sources.json() == []

    blank = await client.post("/v1/profiles", json={"name": "   "})
    assert blank.status_code == 422

    bad_layout = await client.post(
        "/v1/profiles",
        json={"name": "Bad layout", "layout": {"schema": 99, "name": "x", "sections": []}},
    )
    assert bad_layout.status_code == 422, bad_layout.text


async def test_a_new_paper_defaults_to_the_curated_engine(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Legacy-engine deletion step 1 (ADR-0088 amendment 09): a paper created
    through the API — the default-paper stand-in and an explicit create —
    starts on the curated engine, whatever the historical DB server_default
    still says (step 1b flips the column default and existing rows)."""
    user_id = await reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    created = await client.post("/v1/profiles", json={"name": "Second paper"})
    assert created.status_code == 201, created.text

    rows = await session.execute(
        text("SELECT id, composer FROM profiles WHERE user_id = :u"), {"u": user_id}
    )
    composers = {str(row["id"]): row["composer"] for row in rows.mappings()}
    assert composers[default["id"]] == "curated"
    assert composers[created.json()["id"]] == "curated"


async def test_create_paper_rejects_a_nul_byte_in_the_name(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A NUL in the name is schema-valid (1-80 chars) but Postgres text
    cannot store it: creation must answer the coded 422, never the psycopg
    500 the fuzz found (seed 777), and must store nothing."""
    await reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    for name in ("\x00", "a\x00b", "ab\x00", " \x00 "):
        refused = await client.post("/v1/profiles", json={"name": name})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_paper_name"

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"]]

    created = await client.post("/v1/profiles", json={"name": "Fine paper"})
    assert created.status_code == 201, created.text


async def test_create_paper_rejects_a_nul_byte_in_the_layout(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The layout is stored as jsonb, which likewise refuses NUL strings:
    an otherwise-valid layout carrying one answers 422 `invalid_layout`
    naming the field, not a 500 on insert, and stores nothing."""
    import copy

    from app.core.papers import layout_preset

    await reader(client, session)
    default = (await client.get("/v1/profiles/default")).json()

    layout = copy.deepcopy(layout_preset("front_page"))
    layout["sections"][0]["title"] = "Bad \x00 title"
    refused = await client.post("/v1/profiles", json={"name": "Nul layout", "layout": layout})
    assert refused.status_code == 422, refused.text
    body = refused.json()
    assert body["code"] == "invalid_layout"
    assert {"field": "sections[0].title", "code": "bad_value"} in body["errors"]

    listed = (await client.get("/v1/profiles")).json()
    assert [p["id"] for p in listed] == [default["id"]]


async def test_create_paper_limit_is_enforced_by_the_service(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The max_profiles_per_user parameter: at the limit, creation refuses with
    a coded 422 instead of minting paper n+1."""
    from app.services.papers import PaperCreateError, create_paper, get_or_create_default

    user_id = await reader(client, session)
    await get_or_create_default(session, user_id=user_id)
    await session.commit()
    try:
        await create_paper(session, user_id=user_id, name="One too many", max_papers=1)
        raise AssertionError("second paper accepted past the limit")
    except PaperCreateError as error:
        assert error.code == "paper_limit"
        assert error.http_status == 422
