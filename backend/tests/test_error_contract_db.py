"""Slow real-ASGI/Postgres error contract checks."""

from __future__ import annotations

import uuid

import httpx
import jsonschema
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.platform.errors import REGISTRY, status_title
from tests.support import TEST_PASSWORD, make_user
from tests.test_edition_read_path import auth, three_editions

pytestmark = pytest.mark.slow
REQUIRED = {
    "type",
    "title",
    "status",
    "code",
    "category",
    "detail",
    "request_id",
    "retryable",
}


def _validate(spec: dict, operation: dict, response: httpx.Response) -> None:
    documented = operation["responses"][str(response.status_code)]
    if response.status_code == 304:
        assert response.content == b""
        return
    media_type = response.headers["content-type"].split(";")[0]
    schema = documented["content"][media_type]["schema"]
    root = {"$ref": "#/__schema__", "__schema__": schema, "components": spec["components"]}
    jsonschema.Draft202012Validator(root).validate(response.json())


def _assert_problem(response: httpx.Response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["cache-control"] == "private, no-store"
    body = response.json()
    spec = REGISTRY.spec_for(code)
    assert set(body) >= REQUIRED
    assert body["type"] == "about:blank"
    assert body["title"] == status_title(status)
    assert body["status"] == status
    assert spec.status == status
    assert body["code"] == code
    assert spec.code == code
    assert body["category"] == spec.category.value
    assert body["detail"] == spec.detail
    assert body["retryable"] is spec.retryable
    assert body["request_id"] == response.headers["x-request-id"]
    return body


async def test_opening_preserves_etag_304_and_problem_contract(
    api: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    profile, _ = await three_editions(session, user_id=owner)
    foreign_profile, _ = await three_editions(session, user_id=stranger)
    await auth(api, session, owner)
    token = api.cookies.get("tdt_session")
    assert token is not None
    url = f"/v1/profiles/{profile}/editions/by-number"
    spec = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()
    operation = spec["paths"]["/v1/profiles/{profile_id}/editions/by-number/{number}"]["get"]

    success = await api.get(f"{url}/2", headers={"accept-encoding": "identity"})
    assert success.status_code == 200
    _validate(spec, operation, success)
    assert success.headers["cache-control"] == "private, max-age=60"
    assert {"etag", "cache-control", "vary"} <= set(success.headers)
    assert set(success.json()) == {"edition", "previous", "next", "recent", "has_more"}

    conditional = await api.get(
        f"{url}/2",
        headers={"accept-encoding": "identity", "if-none-match": success.headers["etag"]},
    )
    assert conditional.status_code == 304
    assert conditional.content == b""
    _validate(spec, operation, conditional)
    for header in ("etag", "cache-control", "vary"):
        assert conditional.headers[header] == success.headers[header]

    bad_limit = await api.get(f"{url}/2?limit=0", headers={"accept-encoding": "identity"})
    _validate(spec, operation, bad_limit)
    bad_body = _assert_problem(bad_limit, 422, "validation_error")
    assert bad_body["errors"] == [{"field": "limit", "code": "greater_than_equal", "pointer": None}]

    absent = await api.get(
        f"{url}/9",
        headers={"accept-encoding": "identity", "X-Request-ID": "same-404"},
    )
    _validate(spec, operation, absent)
    _assert_problem(absent, 404, "not_found")
    foreign = await api.get(
        f"/v1/profiles/{foreign_profile}/editions/by-number/1",
        headers={"accept-encoding": "identity", "X-Request-ID": "same-404"},
    )
    _validate(spec, operation, foreign)
    _assert_problem(foreign, 404, "not_found")
    assert absent.content == foreign.content
    assert absent.headers["cache-control"] == foreign.headers["cache-control"]

    api.cookies.delete("tdt_session")
    missing = await api.get(
        f"{url}/1",
        headers={"accept-encoding": "identity", "X-Request-ID": "same-401"},
    )
    _validate(spec, operation, missing)
    _assert_problem(missing, 401, "auth_error")
    assert missing.headers["www-authenticate"] == 'Cookie realm="thedailytea"'
    api.cookies.set("tdt_session", "not-a-real-session")
    invalid = await api.get(
        f"{url}/1",
        headers={"accept-encoding": "identity", "X-Request-ID": "same-401"},
    )
    assert invalid.status_code == 401
    _validate(spec, operation, invalid)
    assert invalid.headers["www-authenticate"] == 'Cookie realm="thedailytea"'
    assert invalid.headers["cache-control"] == "private, no-store"
    api.cookies.set("tdt_session", token)


async def test_uniform_credentials_and_migrated_pref_errors(
    api: httpx.AsyncClient, session: AsyncSession
) -> None:
    known_name = f"k{uuid.uuid4().hex[:12]}"
    known = await make_user(session, username=known_name)
    other = await make_user(session, username=f"o{uuid.uuid4().hex[:12]}")
    ip = f"203.0.113.{uuid.uuid4().int % 250 + 1}"
    wrong = await api.post(
        "/v1/login",
        json={"username": known_name, "password": "wrong password"},
        headers={"x-forwarded-for": ip, "X-Request-ID": "uniform"},
    )
    unknown = await api.post(
        "/v1/login",
        json={"username": f"g{uuid.uuid4().hex[:12]}", "password": TEST_PASSWORD},
        headers={"x-forwarded-for": ip, "X-Request-ID": "uniform"},
    )
    assert wrong.status_code == unknown.status_code == 401
    _assert_problem(wrong, 401, "invalid_credentials")
    assert wrong.content == unknown.content

    await auth(api, session, known)
    weather_etag = (await api.get("/v1/account/weather")).headers["etag"]
    appearance_etag = (await api.get("/v1/account/appearance")).headers["etag"]
    await auth(api, session, other)
    mismatch = await api.put(
        "/v1/account/weather",
        json={"location": None, "unit": "F"},
        headers={"If-Match": weather_etag},
    )
    _assert_problem(mismatch, 412, "precondition_failed")
    app_mismatch = await api.put(
        "/v1/account/appearance",
        json={"time_preference": "night"},
        headers={"If-Match": appearance_etag},
    )
    _assert_problem(app_mismatch, 412, "precondition_failed")
    current_etag = (await api.get("/v1/account/appearance")).headers["etag"]
    created = await api.put(
        "/v1/account/appearance",
        json={"time_preference": "day"},
        headers={"If-None-Match": "*"},
    )
    assert created.status_code == 200
    already = await api.put(
        "/v1/account/appearance",
        json={"time_preference": "night"},
        headers={"If-None-Match": "*"},
    )
    _assert_problem(already, 412, "precondition_failed")
    stale = await api.put(
        "/v1/account/appearance",
        json={"time_preference": "night"},
        headers={"If-Match": current_etag},
    )
    _assert_problem(stale, 412, "precondition_failed")
    gone = await api.post(
        "/v1/recipes/probe",
        json={
            "token": "missing",
            "recipe": {"url": "https://example.test", "items": "body", "fields": {}},
        },
    )
    _assert_problem(gone, 410, "page_expired")
