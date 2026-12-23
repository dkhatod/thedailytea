"""The edition-opening operation's typed contract, checked against the live app."""

from __future__ import annotations

import jsonschema
import pytest

from app.config import Settings
from app.export_openapi import DEAD_URL
from app.main import create_app
from tests.support import make_user

OP = "/v1/profiles/{profile_id}/editions/by-number/{number}"


def _spec() -> dict:
    return create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()


def _operation() -> dict:
    return _spec()["paths"][OP]["get"]


def _validate(spec: dict, schema: dict, body: object) -> None:
    root = {"$ref": "#/__schema__", "__schema__": schema, "components": spec["components"]}
    jsonschema.Draft202012Validator(root).validate(body)


def test_opening_operation_declares_its_typed_response_and_headers() -> None:
    spec = _spec()
    operation = spec["paths"][OP]["get"]
    response = operation["responses"]["200"]
    assert response["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/EditionLookupResponse"
    }
    assert set(response["headers"]) >= {"ETag", "Cache-Control", "Vary"}
    schema = spec["components"]["schemas"]["EditionLookupResponse"]
    assert set(schema["required"]) == {"edition", "previous", "next", "recent", "has_more"}
    for neighbour in ("previous", "next"):
        nullable = schema["properties"][neighbour]["anyOf"]
        assert {"$ref": "#/components/schemas/EditionSummary"} in nullable
        assert {"type": "null"} in nullable
    recent_items = schema["properties"]["recent"]["items"]
    assert recent_items == {"$ref": "#/components/schemas/EditionSummary"}


def test_opening_operation_declares_its_real_error_and_conditional_contract() -> None:
    spec = _spec()
    operation = _operation()
    responses = operation["responses"]
    assert set(responses) == {"200", "304", "401", "404", "422", "default"}
    assert "content" not in responses["304"]
    assert set(responses["304"]["headers"]) >= {"ETag", "Cache-Control", "Vary"}
    for status in ("401", "404", "422"):
        content = responses[status]["content"]
        assert set(content) == {"application/problem+json"}
        assert content["application/problem+json"]["schema"] == {
            "$ref": "#/components/schemas/Problem"
        }
    default = responses["default"]
    assert set(default["content"]) == {"application/problem+json"}
    assert default["content"]["application/problem+json"]["schema"] == {
        "$ref": "#/components/schemas/Problem"
    }
    problem = spec["components"]["schemas"]["Problem"]
    assert set(problem["required"]) == {
        "type",
        "title",
        "status",
        "code",
        "category",
        "detail",
        "request_id",
        "retryable",
    }
    field_error = spec["components"]["schemas"]["ProblemFieldError"]
    assert set(field_error["required"]) == {"field", "code", "pointer"}
    assert "errors" in problem["properties"]


def test_opening_operation_declares_cookie_security_and_limit_contract() -> None:
    spec = _spec()
    operation = _operation()
    assert spec["components"]["securitySchemes"]["cookieAuth"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": "tdt_session",
    }
    assert operation["security"] == [{"cookieAuth": []}]
    parameters = operation["parameters"]
    assert not [p for p in parameters if p.get("in") == "cookie"]
    limit = next(p for p in parameters if p["name"] == "limit")
    assert limit["schema"] == {
        "type": "integer",
        "maximum": 100,
        "minimum": 1,
        "default": 100,
        "title": "Limit",
    }


@pytest.mark.slow
async def test_live_opening_transcripts_validate_against_the_documented_contract(
    client, session
) -> None:
    from tests.test_edition_read_path import auth, three_editions

    spec = _spec()
    operation = _operation()

    def assert_contract(response, status: int) -> None:
        documented = operation["responses"].get(str(status))
        assert documented is not None, status
        if status == 304:
            assert response.content == b""
        else:
            media_type = response.headers.get("content-type", "").split(";")[0]
            assert media_type in documented["content"], (status, media_type)
            schema = documented["content"][media_type]["schema"]
            _validate(spec, schema, response.json())
        for header in documented.get("headers", {}):
            assert header.lower() in response.headers, (status, header)

    owner = await make_user(session)
    profile, _ = await three_editions(session, user_id=owner)
    stranger = await make_user(session)
    foreign_profile, _ = await three_editions(session, user_id=stranger)
    await auth(client, session, owner)
    token = client.cookies.get("tdt_session")
    url = f"/v1/profiles/{profile}/editions/by-number"

    success = await client.get(f"{url}/2", headers={"accept-encoding": "identity"})
    assert success.status_code == 200
    assert_contract(success, 200)
    body = success.json()
    assert set(body) == {"edition", "previous", "next", "recent", "has_more"}
    assert body["edition"]["number"] == 2
    assert body["previous"]["number"] == 1
    assert body["next"]["number"] == 3

    limited = await client.get(f"{url}/2?limit=1", headers={"accept-encoding": "identity"})
    assert limited.status_code == 200
    assert_contract(limited, 200)
    assert len(limited.json()["recent"]) == 1
    assert limited.json()["has_more"] is True

    for bad_limit in ("0", "101", "abc"):
        bad = await client.get(
            f"{url}/2?limit={bad_limit}", headers={"accept-encoding": "identity"}
        )
        assert bad.status_code == 422, bad_limit
        assert_contract(bad, 422)

    absent = await client.get(f"{url}/9", headers={"accept-encoding": "identity"})
    assert absent.status_code == 404
    assert_contract(absent, 404)

    foreign = await client.get(
        f"/v1/profiles/{foreign_profile}/editions/by-number/1",
        headers={"accept-encoding": "identity"},
    )
    assert foreign.status_code == 404
    assert_contract(foreign, 404)

    etag = success.headers["etag"]
    conditional = await client.get(
        f"{url}/2", headers={"accept-encoding": "identity", "if-none-match": etag}
    )
    assert conditional.status_code == 304
    assert_contract(conditional, 304)
    for header in ("etag", "cache-control", "vary"):
        assert conditional.headers[header] == success.headers[header]

    client.cookies.delete("tdt_session")
    unauthenticated = await client.get(f"{url}/1", headers={"accept-encoding": "identity"})
    assert unauthenticated.status_code == 401
    assert_contract(unauthenticated, 401)

    client.cookies.set("tdt_session", "not-a-real-session")
    invalid = await client.get(f"{url}/1", headers={"accept-encoding": "identity"})
    assert invalid.status_code == 401
    assert_contract(invalid, 401)
    client.cookies.set("tdt_session", token)
