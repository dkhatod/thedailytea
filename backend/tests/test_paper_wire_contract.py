"""The clean v1 paper wire: /v1/papers and paper_id, with no profile compatibility door.

Owner decision dec-clean-papers-rename-2026-12-24 approves the rename with no
aliases, shim or dual wire. This pins the produced OpenAPI, every wire shape
that carries a paper identity, and the HTTP 404/401 boundary.
"""

from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient

from app.export_openapi import build_spec
from app.main import create_app
from tests.test_main import make_settings

PAPER_PATHS = (
    "/v1/papers",
    "/v1/papers/default",
    "/v1/papers/{paper_id}",
    "/v1/papers/{paper_id}/desks",
    "/v1/papers/{paper_id}/editions",
    "/v1/papers/{paper_id}/editions/by-number/{number}",
    "/v1/papers/{paper_id}/editions/preview",
    "/v1/papers/{paper_id}/home",
    "/v1/papers/{paper_id}/library/sources",
    "/v1/papers/{paper_id}/memory",
    "/v1/papers/{paper_id}/schedule",
    "/v1/papers/{paper_id}/sources",
    "/v1/papers/{paper_id}/sources/{source_id}",
    "/v1/papers/{paper_id}/status",
)

PAPER_ID_SCHEMAS = (
    "AddFeedRequest",
    "AddPluginRequest",
    "AddRecipeRequest",
    "AddSourceResponse",
    "AddSubstackRequest",
    "EditionDetailResponse",
    "EditionPreviewResponse",
    "EditionWhyResponse",
    "FailedPaperJobResponse",
    "OnboardingPaperResponse",
    "OnboardingResponse",
    "PaperSourceOut",
)


def _app():
    return create_app(make_settings())


def test_openapi_publishes_only_the_paper_wire() -> None:
    spec = build_spec()
    paths = set(spec["paths"])
    assert set(PAPER_PATHS) <= paths
    assert not [p for p in paths if p.startswith("/v1/profiles") or "profile_id" in p]
    assert "profile_id" not in json.dumps(spec)

    schemas = spec["components"]["schemas"]
    for name in PAPER_ID_SCHEMAS:
        props = schemas[name]["properties"]
        assert "paper_id" in props, f"{name} lost paper_id"
        assert "profile_id" not in props, f"{name} kept profile_id"

    for path in PAPER_PATHS[2:]:
        for operation in spec["paths"][path].values():
            names = {p["name"] for p in operation.get("parameters", [])}
            if "paper_id" in path:
                assert "paper_id" in names, path
                assert "profile_id" not in names, path

    job_params = spec["paths"]["/v1/jobs/failures"]["get"]["parameters"]
    job_names = {p["name"] for p in job_params}
    assert "paper_id" in job_names
    assert "profile_id" not in job_names


def test_profiles_urls_are_404_and_papers_urls_require_auth() -> None:
    app = _app()
    paper_id = uuid.uuid4()
    with TestClient(app) as client:
        for method, path in (
            ("GET", "/v1/profiles"),
            ("POST", "/v1/profiles"),
            ("GET", "/v1/profiles/default"),
            ("GET", f"/v1/profiles/{paper_id}"),
            ("GET", f"/v1/profiles/{paper_id}/home"),
        ):
            response = client.request(method, path, json={})
            assert response.status_code in (404, 405), (
                method,
                path,
                response.status_code,
                response.text,
            )

        for method, path in (
            ("GET", "/v1/papers"),
            ("POST", "/v1/papers"),
            ("GET", "/v1/papers/default"),
            ("GET", f"/v1/papers/{paper_id}"),
            ("GET", f"/v1/papers/{paper_id}/home"),
            ("GET", f"/v1/papers/{paper_id}/memory"),
        ):
            response = client.request(method, path, json={})
            assert response.status_code == 401, (
                method,
                path,
                response.status_code,
                response.text,
            )
