"""Fast contract tests for the backend error kernel."""

from __future__ import annotations

import ast
import contextlib
import json
import logging
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import Settings
from app.core.errors import AppError
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.platform.errors import (
    MAX_FIELD_ERRORS,
    REGISTRY,
    Category,
    ErrorRegistry,
    ErrorSpec,
    encode_pointer,
    install_error_handlers,
    normalize_app_errors,
    normalize_validation_errors,
    problem,
    status_title,
)
from app.platform.errors.fields import MAX_FIELD_ERRORS as CAP
from app.platform.errors.spec import ALLOWED_STATUSES, RETRYABLE
from app.request_ids import install_request_ids
from app.services.extension_catalog import InvalidCapabilityError, UnsupportedCapabilityError

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"
CATEGORIES = {
    "validation",
    "auth",
    "forbidden",
    "not_found",
    "conflict",
    "precondition",
    "gone",
    "rate_limit",
    "dependency",
    "internal",
    "cancelled",
    "unavailable",
}


def _spec() -> dict[str, Any]:
    return create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()


def test_registry_specs_respect_the_closed_matrix() -> None:
    codes = [spec.code for spec in REGISTRY]
    assert len(codes) == len(set(codes))
    assert CAP == MAX_FIELD_ERRORS == 50
    pattern = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$")
    for spec in REGISTRY:
        assert pattern.fullmatch(spec.code)
        assert spec.status in ALLOWED_STATUSES[spec.category]
        assert spec.retryable is RETRYABLE[spec.category]
        assert spec.category not in (Category.UNAVAILABLE, Category.CANCELLED)
        assert not any(mark in spec.detail for mark in "{}%")
        assert spec.owner
    assert set(REGISTRY.codes()) >= {
        "not_found",
        "validation_error",
        "invalid_json",
        "method_not_allowed",
        "payload_too_large",
        "unsupported_media_type",
        "invalid_cursor",
        "invalid_source_link",
        "invalid_desk_choice",
        "weather_session_mismatch",
        "appearance_session_mismatch",
        "appearance_already_saved",
        "invalid_paper_name",
        "paper_limit",
        "invalid_channel",
        "reserved_channel",
        "too_many_channels",
        "unsupported_source",
        "source_not_found",
        "source_unreachable",
        "source_empty",
        "unsupported_capability",
        "invalid_capability",
        "internal_error",
    }


def test_error_spec_and_registry_reject_bad_specs() -> None:
    good = ErrorSpec("good_code", Category.VALIDATION, 422, False, "platform", "not valid")
    with pytest.raises(ValueError):
        ErrorSpec("Bad-Code", Category.VALIDATION, 422, False, "platform", "bad")
    with pytest.raises(ValueError):
        ErrorSpec("bad_detail", Category.VALIDATION, 422, False, "platform", "bad {value}")
    with pytest.raises(ValueError):
        ErrorSpec("bad_status", Category.AUTH, 422, False, "platform", "bad")
    with pytest.raises(ValueError):
        ErrorSpec("bad_retry", Category.VALIDATION, 422, True, "platform", "bad")
    with pytest.raises(ValueError):
        ErrorRegistry([good, good])
    with pytest.raises(ValueError):
        ErrorRegistry(
            [ErrorSpec("client_only", Category.UNAVAILABLE, 503, True, "platform", "down")]
        )


def _app_error_classes() -> list[tuple[str, str | None, int | None]]:
    rows: list[tuple[str, str | None, int | None]] = []
    for path in sorted(APP.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            bases = {getattr(base, "id", getattr(base, "attr", "")) for base in node.bases}
            if not bases & {"AppError", "AuthError", "RepositoryError"}:
                continue
            attrs: dict[str, Any] = {}
            for statement in node.body:
                if isinstance(statement, ast.Assign):
                    for target in statement.targets:
                        if isinstance(target, ast.Name) and target.id in ("code", "http_status"):
                            with contextlib.suppress(Exception):
                                attrs[target.id] = ast.literal_eval(statement.value)
            rows.append((node.name, attrs.get("code"), attrs.get("http_status")))
    return rows


def test_every_static_app_error_resolves_a_matching_spec() -> None:
    rows = _app_error_classes()
    assert rows
    for name, code, status in rows:
        if code is None:
            continue
        spec = REGISTRY.spec_for(code)
        if status is not None:
            assert status == spec.status, name


def test_api_has_no_http_exception_direct_problem_or_207() -> None:
    for path in sorted((APP / "api").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    assert alias.name != "HTTPException", path
            if isinstance(node, ast.ClassDef):
                bases = {getattr(base, "id", getattr(base, "attr", "")) for base in node.bases}
                assert "HTTPException" not in bases, path
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    assert node.func.id not in {"problem", "HTTPException"}, path
                for keyword in node.keywords:
                    if keyword.arg == "status_code" and isinstance(keyword.value, ast.Constant):
                        assert keyword.value.value != 207, path


@pytest.mark.parametrize(
    ("tokens", "expected"),
    [
        ([], ""),
        (["a"], "/a"),
        (["a/b", "c~d"], "/a~1b/c~0d"),
        (["~01"], "/~001"),
        (["items", 0, "name"], "/items/0/name"),
    ],
)
def test_pointer_encoding(tokens: list[object], expected: str) -> None:
    assert encode_pointer(tokens) == expected


def test_validation_field_errors_have_pointer_field_and_cap() -> None:
    errors = [
        {"loc": ("body", "items", 0, "name"), "type": "string_type", "input": "secret"},
        {"loc": ("query", "limit"), "type": "greater_than_equal"},
        {"loc": ("body",), "type": "model_attributes_type"},
    ]
    normalized, truncated = normalize_validation_errors(errors)
    assert normalized == [
        {"field": "items.0.name", "code": "string_type", "pointer": "/items/0/name"},
        {"field": "limit", "code": "greater_than_equal", "pointer": None},
        {"field": "", "code": "model_attributes_type", "pointer": ""},
    ]
    assert truncated is False
    assert "secret" not in json.dumps(normalized)
    many = [{"loc": ("body", "f", index), "type": "bad"} for index in range(60)]
    capped, was_capped = normalize_validation_errors(many)
    assert was_capped is True
    assert len(capped) == 50
    assert capped[0]["field"] == "f.0"
    assert capped[-1]["field"] == "f.49"
    exact, was_capped = normalize_validation_errors(many[:50])
    assert was_capped is False
    assert len(exact) == 50


def test_app_field_errors_get_section_pointers_and_cap() -> None:
    errors, truncated = normalize_app_errors(
        "invalid_settings",
        [
            {"field": "url", "code": "read_only"},
            {"field": "full_text", "code": "not_a_secret"},
        ],
    )
    assert errors == [
        {"field": "url", "code": "read_only", "pointer": "/config/url"},
        {"field": "full_text", "code": "not_a_secret", "pointer": "/secrets/full_text"},
    ]
    assert truncated is False
    recipe, _ = normalize_app_errors(
        "invalid_recipe", [{"field": "fields.title.selector", "code": "bad_value"}]
    )
    assert recipe[0]["pointer"] == "/recipe/fields/title/selector"
    capped, was_capped = normalize_app_errors(
        "invalid_recipe", [{"field": f"f{index}", "code": "bad"} for index in range(55)]
    )
    assert was_capped is True and len(capped) == 50


def _bare_app() -> FastAPI:
    app = FastAPI()
    install_request_ids(app)
    install_error_handlers(app)
    return app


class _DynamicError(AppError):
    http_status = 500

    def __init__(self, code: str) -> None:
        super().__init__("CANARY-secret-detail")
        self.code = code
        if code == "rate_limited":
            self.retry_after = 7


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (UnsupportedCapabilityError("CANARY-package", "CANARY-reason"), "unsupported_capability"),
        (InvalidCapabilityError("CANARY-package", "CANARY-reason"), "invalid_capability"),
    ],
)
async def test_capability_errors_reach_the_problem_contract(error: AppError, code: str) -> None:
    app = _bare_app()

    @app.get("/capability")
    async def capability_failure() -> None:
        raise error

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/capability", headers={"X-Request-ID": "cap-1"})
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    assert body["category"] == "validation"
    assert body["retryable"] is False
    assert body["detail"] == REGISTRY.spec_for(code).detail
    assert body["request_id"] == "cap-1"
    assert response.headers["x-request-id"] == "cap-1"
    assert "CANARY" not in response.text


@pytest.mark.parametrize("spec", list(REGISTRY), ids=lambda spec: spec.code)
async def test_every_registry_code_serializes_safely(spec: ErrorSpec) -> None:
    app = _bare_app()

    @app.get("/boom/{code}")
    async def boom(code: str) -> None:
        raise _DynamicError(code)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get(f"/boom/{spec.code}", headers={"X-Request-ID": "fixed-id"})
    assert response.status_code == spec.status
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-request-id"] == "fixed-id"
    body = response.json()
    assert body["type"] == "about:blank"
    assert body["title"] == status_title(spec.status)
    assert body["status"] == spec.status
    assert body["code"] == spec.code
    assert body["category"] == spec.category.value
    assert body["detail"] == spec.detail
    assert body["request_id"] == "fixed-id"
    assert body["retryable"] is spec.retryable
    assert "CANARY" not in response.text
    if spec.status == 401:
        assert response.headers["www-authenticate"] == 'Cookie realm="thedailytea"'
    if spec.code == "rate_limited":
        assert response.headers["retry-after"] == "7"


async def test_unknown_code_and_unexpected_error_do_not_echo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = _bare_app()

    @app.get("/unknown")
    async def unknown() -> None:
        raise _DynamicError("no_such_code")

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("CANARY-runtime")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as client:
        unknown_response = await client.get("/unknown")
        crash_response = await client.get("/crash")
    for response in (unknown_response, crash_response):
        assert response.status_code == 500
        body = response.json()
        assert body["code"] == "internal_error"
        assert body["category"] == "internal"
        assert body["detail"] == REGISTRY.spec_for("internal_error").detail
        assert body["retryable"] is False
        assert "CANARY" not in response.text
    assert "no_such_code" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "CANARY" not in caplog.text


async def test_unhandled_error_log_keeps_the_returned_request_id() -> None:
    from app.main import _JsonFormatter

    app = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32))

    @app.get("/probe-crash")
    async def crash() -> None:
        raise RuntimeError("CANARY-secret")

    formatted: list[str] = []

    class CaptureHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            formatted.append(self.format(record))

    handler = CaptureHandler()
    handler.setFormatter(_JsonFormatter())
    logger = logging.getLogger("app.platform.errors")
    logger.addHandler(handler)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        ) as client:
            response = await client.get("/probe-crash", headers={"X-Request-ID": "crash-id"})
    finally:
        logger.removeHandler(handler)
    assert response.status_code == 500
    assert response.headers["x-request-id"] == response.json()["request_id"] == "crash-id"
    record = json.loads(next(line for line in formatted if "unhandled error" in line))
    assert record["request_id"] == "crash-id"
    assert "CANARY" not in "\n".join(formatted)


async def test_framework_404_405_400_413_415_and_allow() -> None:
    app = _bare_app()

    @app.get("/ok")
    async def ok() -> dict[str, str]:
        return {"ok": "yes"}

    @app.get("/http/{status}")
    async def http_error(status: int) -> None:
        raise StarletteHTTPException(status, detail="CANARY-detail")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        missing = await client.get("/missing")
        wrong_method = await client.post("/ok")
        bad_json = await client.get("/http/400")
        too_large = await client.get("/http/413")
        media = await client.get("/http/415")
        auth = await client.get("/http/401")
    assert missing.status_code == 404 and missing.json()["code"] == "not_found"
    assert wrong_method.status_code == 405
    assert wrong_method.json()["code"] == "method_not_allowed"
    assert "GET" in wrong_method.headers["allow"]
    assert bad_json.status_code == 400 and bad_json.json()["code"] == "invalid_json"
    assert too_large.status_code == 413 and too_large.json()["code"] == "payload_too_large"
    assert media.status_code == 415 and media.json()["code"] == "unsupported_media_type"
    assert auth.status_code == 401 and auth.headers["www-authenticate"]
    expected_categories = (
        (missing, "not_found"),
        (wrong_method, "validation"),
        (bad_json, "validation"),
        (too_large, "validation"),
        (media, "validation"),
        (auth, "auth"),
    )
    for response, expected in expected_categories:
        assert "CANARY" not in response.text
        assert response.headers["cache-control"] == "private, no-store"
        assert response.json()["category"] == expected


def test_real_app_framework_malformed_json_dict_validation_and_request_id() -> None:
    app = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32))

    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            malformed = await client.post(
                "/v1/signup",
                content=b"{bad",
                headers={"content-type": "application/json", "X-Request-ID": "bad id!"},
            )
            assert malformed.status_code == 400
            body = malformed.json()
            assert body["code"] == "invalid_json"
            assert "errors" not in body
            generated = malformed.headers["x-request-id"]
            assert re.fullmatch(r"[0-9a-f]{32}", generated)
            assert body["request_id"] == generated
            assert body["title"] == "Bad Request"

            bad_dict = await client.post(
                "/v1/signup",
                json={"username": 123, "password": "CANARY-password"},
                headers={"X-Request-ID": "client-ref_1.2-3"},
            )
            assert bad_dict.status_code == 422
            validated = bad_dict.json()
            assert validated["request_id"] == "client-ref_1.2-3"
            assert bad_dict.headers["x-request-id"] == "client-ref_1.2-3"
            assert validated["errors"] == [
                {"field": "username", "code": "string_type", "pointer": "/username"}
            ]
            assert "CANARY" not in bad_dict.text
            assert "input" not in validated
            assert validated["errors"][0].keys() == {"field", "code", "pointer"}

            array_root = await client.post("/v1/signup", json=[])
            assert array_root.status_code == 422
            root_error = array_root.json()["errors"][0]
            assert root_error["pointer"] == ""
            assert root_error["field"] == ""

            unauth = await client.get(
                "/v1/profiles/00000000-0000-0000-0000-000000000000/editions/by-number/1"
            )
            assert unauth.status_code == 401
            assert unauth.json()["code"] == "auth_error"
            assert unauth.headers["www-authenticate"] == 'Cookie realm="thedailytea"'
            assert unauth.headers["cache-control"] == "private, no-store"
            assert unauth.json()["request_id"] == unauth.headers["x-request-id"]

            health = await client.get("/healthz", headers={"X-Request-ID": "a" * 32})
            assert health.status_code == 200
            assert health.headers["x-request-id"] == "a" * 32
            too_long = await client.get("/healthz", headers={"X-Request-ID": "a" * 65})
            assert too_long.headers["x-request-id"] != "a" * 65
            assert re.fullmatch(r"[0-9a-f]{32}", too_long.headers["x-request-id"])

    import asyncio

    asyncio.run(check())


def test_problem_serializer_matches_request_id_and_defaults() -> None:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/direct")
    async def direct(request: Request):
        return problem(request, 404, "not_found", headers={"Allow": "GET"})

    async def check() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/direct", headers={"X-Request-ID": "direct-1"})
        assert response.status_code == 404
        assert response.json()["request_id"] == "direct-1"
        assert response.headers["x-request-id"] == "direct-1"
        assert response.headers["cache-control"] == "private, no-store"

    import asyncio

    asyncio.run(check())


def test_openapi_declares_problem_default_and_no_validation_schema() -> None:
    spec = _spec()
    schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas
    problem_schema = schemas["Problem"]
    assert set(problem_schema["required"]) == {
        "type",
        "title",
        "status",
        "code",
        "category",
        "detail",
        "request_id",
        "retryable",
    }
    assert set(problem_schema["properties"]["category"]["enum"]) == CATEGORIES
    assert set(schemas["ProblemFieldError"]["required"]) == {"field", "code", "pointer"}
    assert "errors_truncated" in problem_schema["properties"]
    for health_path in ("/healthz", "/readyz"):
        assert "default" not in spec["paths"][health_path]["get"]["responses"]
    operation_count = 0
    for path, path_item in spec["paths"].items():
        if path in ("/healthz", "/readyz"):
            continue
        for method, operation in path_item.items():
            if method not in ("get", "put", "post", "delete", "patch", "options", "head", "trace"):
                continue
            operation_count += 1
            responses = operation["responses"]
            assert "default" in responses
            default_content = responses["default"]["content"]
            assert set(default_content) == {"application/problem+json"}
            assert default_content["application/problem+json"]["schema"] == {
                "$ref": "#/components/schemas/Problem"
            }
            assert "X-Request-ID" in responses["default"]["headers"]
            for status, response in responses.items():
                content = response.get("content", {})
                assert "HTTPValidationError" not in json.dumps(content)
                if status == "422":
                    assert set(content) == {"application/problem+json"}
                    assert content["application/problem+json"]["schema"] == {
                        "$ref": "#/components/schemas/Problem"
                    }
                    assert "X-Request-ID" in response.get("headers", {})
                if status == "401":
                    assert "WWW-Authenticate" in response.get("headers", {})
                    assert "X-Request-ID" in response.get("headers", {})
    assert operation_count > 0


def test_opening_contract_responses_are_declared() -> None:
    spec = _spec()
    operation = spec["paths"]["/v1/profiles/{profile_id}/editions/by-number/{number}"]["get"]
    responses = operation["responses"]
    assert set(responses) == {"200", "304", "401", "404", "422", "default"}
    assert responses["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/EditionLookupResponse"
    }
    assert set(responses["200"]["headers"]) >= {"ETag", "Cache-Control", "Vary"}
    assert "content" not in responses["304"]
    assert set(responses["304"]["headers"]) >= {"ETag", "Cache-Control", "Vary"}
    for status in ("401", "404", "422"):
        assert set(responses[status]["content"]) == {"application/problem+json"}
    assert spec["components"]["securitySchemes"]["cookieAuth"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": "tdt_session",
    }
    assert operation["security"] == [{"cookieAuth": []}]
    assert not [p for p in operation["parameters"] if p.get("in") == "cookie"]
