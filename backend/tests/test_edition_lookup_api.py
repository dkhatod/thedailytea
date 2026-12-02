"""Reader edition lookup remains scoped and independent of archive depth."""

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.support import make_user
from tests.test_edition_api import _auth_cookie, _compose_now, _paper_with_item

pytestmark = pytest.mark.slow
pytest_plugins = ["tests.test_edition_api"]


async def test_lookup_by_number_is_owned_and_matches_list_summary(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper_with_item(session, user)
    await _auth_cookie(client, session, user)
    await _compose_now(session, profile, user)
    await _compose_now(session, profile, user)
    listing = (await client.get(f"/v1/profiles/{profile}/editions")).json()["items"]
    first = next(item for item in listing if item["number"] == 1)
    second = next(item for item in listing if item["number"] == 2)
    await session.execute(
        text(
            "INSERT INTO editions (profile_id,user_id,number,local_date,composed_at,"
            "trigger,status,frozen_layout,frozen_sources,composer_version) "
            "SELECT :p,:u,n,CURRENT_DATE,now() + n * interval '1 second',"
            "'manual','ready','{}','{}','test' FROM generate_series(3,503) n"
        ),
        {"p": profile, "u": user},
    )
    await session.commit()
    path = f"/v1/profiles/{profile}/editions/by-number/1"
    response = await client.get(path)
    assert response.status_code == 200
    assert response.json() == first
    assert (await client.get(path, params={"neighbour": "newer"})).json() == second
    assert (await client.get(path, params={"neighbour": "older"})).status_code == 404
    assert (await client.get(f"/v1/profiles/{profile}/editions/by-number/999")).status_code == 404
    other = await make_user(session)
    await _auth_cookie(client, session, other)
    assert (await client.get(path)).status_code == 404
