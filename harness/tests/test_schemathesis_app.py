"""The schemathesis fixture: cookie injection and the editions list contract."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

from app.main import create_app
from app.schemas.edition_summary import EditionListResponse

# Loaded by path, as the other harness suites load their subjects: pytest's
# importlib mode never puts the repo root on sys.path, so `harness.tests`
# is not importable here (the nightly CLI imports it as a package instead).
_spec = importlib.util.spec_from_file_location(
    "schemathesis_app", Path(__file__).with_name("schemathesis_app.py")
)
assert _spec is not None and _spec.loader is not None
schemathesis_app = ModuleType("schemathesis_app")
_spec.loader.exec_module(schemathesis_app)
CookieInjector = schemathesis_app.CookieInjector
DEAD_URL = schemathesis_app.DEAD_URL
cookie_header_from_file = schemathesis_app.cookie_header_from_file
schemathesis_settings = schemathesis_app.schemathesis_settings


def _scope(kind: str, headers: list[tuple[bytes, bytes]]) -> dict[str, Any]:
    return {"type": kind, "headers": headers}


def _recording_app(captured: list[dict[str, Any]]) -> Any:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        captured.append(scope)
        await send({"type": "http.response.start", "status": 200, "headers": []})

    return app


async def test_cookie_injector_adds_the_minted_cookie() -> None:
    captured: list[dict[str, Any]] = []
    app = CookieInjector(_recording_app(captured), "tdt_session=minted")
    await app(_scope("http", [(b"host", b"test")]), _receive, _send)
    headers = dict(captured[0]["headers"])
    assert headers[b"cookie"] == b"tdt_session=minted"
    assert headers[b"host"] == b"test"


async def test_cookie_injector_replaces_a_fuzzed_cookie() -> None:
    # The fuzzed user is always the minted user: a generated Cookie header
    # must not survive the wrapper.
    captured: list[dict[str, Any]] = []
    app = CookieInjector(_recording_app(captured), "tdt_session=minted")
    scope = _scope("http", [(b"cookie", b"tdt_session=fuzzed"), (b"host", b"test")])
    await app(scope, _receive, _send)
    cookies = [v for k, v in captured[0]["headers"] if k.lower() == b"cookie"]
    assert cookies == [b"tdt_session=minted"]


async def test_cookie_injector_leaves_non_http_scopes_alone() -> None:
    captured: list[dict[str, Any]] = []
    app = CookieInjector(_recording_app(captured), "tdt_session=minted")
    scope: dict[str, Any] = {"type": "lifespan", "headers": []}
    await app(scope, _receive, _send)
    assert captured[0] is scope


async def test_cookie_injector_without_a_cookie_is_a_passthrough() -> None:
    captured: list[dict[str, Any]] = []
    app = CookieInjector(_recording_app(captured), "")
    scope = _scope("http", [(b"host", b"test")])
    await app(scope, _receive, _send)
    assert captured[0] is scope


async def _receive() -> dict[str, Any]:
    return {"type": "http.request", "body": b""}


async def _send(message: dict[str, Any]) -> None:
    return None


def test_cookie_header_from_file_accepts_a_bare_token(tmp_path: Path) -> None:
    bare = tmp_path / "cookie.txt"
    bare.write_text("tok123\n", encoding="utf-8")
    assert cookie_header_from_file(bare) == "tdt_session=tok123"
    headed = tmp_path / "headed.txt"
    headed.write_text("tdt_session=tok123\n", encoding="utf-8")
    assert cookie_header_from_file(headed) == "tdt_session=tok123"


def test_app_wrapper_is_the_wrapped_real_app() -> None:
    # Importing the module (as `--app ...:app_wrapper` does) must build the
    # wrapper without connecting anywhere.
    assert isinstance(schemathesis_app.app_wrapper, CookieInjector)


def test_list_editions_response_model_matches_the_wire_shape() -> None:
    # Shape parity: the spec's declared 200 body for the editions list is
    # exactly EditionListResponse, whose fields are the hand-built wire
    # shape {items, next_cursor} the handler has always sent (the DB-backed
    # editions tests pin the bytes; this pins the declaration).
    spec = create_app(schemathesis_settings(DEAD_URL)).openapi()
    operation = spec["paths"]["/v1/profiles/{profile_id}/editions"]["get"]
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/EditionListResponse"}
    declared = spec["components"]["schemas"]["EditionListResponse"]["properties"]
    assert set(declared) == set(EditionListResponse.model_fields) == {"items", "next_cursor"}
    assert declared["items"]["items"] == {"$ref": "#/components/schemas/EditionSummary"}
