"""Weather preference NUL refusal.

Marked `slow`: the reader routes read and write through the disposable Postgres.
"""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests import test_reader_prefs as reader_tests

pytestmark = pytest.mark.slow

_reader = reader_tests._reader
client = reader_tests.client


def _at_edges(template: str) -> list[str]:
    return [template.format("\x00")]


async def test_a_weather_label_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    token = (await client.get("/v1/me/weather")).json()["write_token"]
    for label in _at_edges("{}Town"):
        refused = await client.put(
            "/v1/me/weather",
            json={
                "location": {"version": 1, "label": label, "latitude": 1.0, "longitude": 2.0},
                "unit": "F",
                "mode": "manual",
            },
            headers={"X-Weather-Token": token},
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_weather_prefs"
    saved = (await client.get("/v1/me/weather")).json()
    assert saved["saved"] is False
    assert saved["preferences"]["location"] is None
