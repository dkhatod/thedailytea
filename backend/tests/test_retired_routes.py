"""Dead route-disposition endpoints stay retired: no OpenAPI path, no auth/validation door, 404/405.

The approved clean-v1 route disposition removes the old settings projections
(R4-R7), the dead bulk channel route (R1), and the account-wide Forget route
(R14). This is the static and HTTP witness that none came back, while the live
neighbours stay mounted.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

DEAD_URL = "postgresql+psycopg://dailytea:dailytea@127.0.0.1:1/not_used"

RETIRED_PATHS = (
    "/v1/sources/tags",
    "/v1/profiles/{profile_id}/settings/sources",
    "/v1/profiles/{profile_id}/settings/tags",
    "/v1/profiles/{profile_id}/settings/sources/lookup",
    "/v1/profiles/{profile_id}/settings/coverage",
    "/v1/reads",
)

LIVE_PATHS = (
    "/v1/sources/{source_id}/tags",
    "/v1/sources/{source_id}/settings",
    "/v1/profiles/{profile_id}/library/sources",
    "/v1/profiles/{profile_id}/memory",
    "/v1/editions/{edition_id}/reads",
    "/v1/editions/{edition_id}/reads/{item_id}",
)

REQUESTS = (
    ("PUT", "/v1/sources/tags"),
    ("GET", "/v1/profiles/{profile}/settings/sources"),
    ("GET", "/v1/profiles/{profile}/settings/tags"),
    ("POST", "/v1/profiles/{profile}/settings/sources/lookup"),
    ("POST", "/v1/profiles/{profile}/settings/coverage"),
    ("DELETE", "/v1/reads"),
)


def _app() -> object:
    return create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32))


def test_the_retired_paths_are_not_in_openapi_and_live_neighbours_remain() -> None:
    paths = set(_app().openapi()["paths"])  # type: ignore[attr-defined]
    assert set(RETIRED_PATHS).isdisjoint(paths)
    assert set(LIVE_PATHS) <= paths


def test_the_retired_urls_answer_404_or_405_never_an_auth_or_validation_door() -> None:
    with TestClient(_app()) as client:  # type: ignore[arg-type]
        for method, path in REQUESTS:
            response = client.request(method, path.format(profile=uuid.uuid4()), json={})
            assert response.status_code in (404, 405), (
                method,
                path,
                response.status_code,
                response.text,
            )
