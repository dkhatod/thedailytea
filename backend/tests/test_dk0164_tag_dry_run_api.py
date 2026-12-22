"""`GET /v1/sources/tag-dry-run` is gone (ADR-0088 amendment 09; S2).

The dry run ranged over legacy layouts through the legacy matcher; both consumers
were removed. The source-tags planner itself stays (`services/source_tags.py`).
"""

from __future__ import annotations

import httpx2 as httpx
import pytest

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def test_the_tag_dry_run_route_is_gone(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    response = await api.get("/v1/sources/tag-dry-run")
    # The GET route is gone; the sibling `/sources/{id}` method set answers 405.
    assert response.status_code == 405, response.text
