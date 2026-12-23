"""Entry-point tests (docs/ARCHITECTURE.md §10, §13; TASK-0001-foundation step 9).

`/healthz` is liveness, `/readyz` is readiness (DB round-trip + migration head),
both unauthenticated. Logging is structured JSON with a request ID, and the
redaction filter must make it impossible to log a secret by accident.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.log_redaction import REDACTED, redact
from app.main import (
    _JsonFormatter,
    _RedactionFilter,
    request_id_var,
    setup_logging,
)
from app.worker import RUN_WORKER_ENV, register_plugins, worker_main

DEAD_URL = "postgresql://user:pass@localhost:1/nodb"  # port 1: connection refused
VALID_KEY = "k" * 32


def make_settings(**overrides: object) -> Settings:
    base: dict = {
        "database_url": DEAD_URL,
        "secrets_key": VALID_KEY,
        "telemetry": False,
        "test_database_url": None,
    }
    base.update(overrides)
    return Settings(**base)


@pytest.fixture()  # Local, not `api`: a sync TestClient over a settings-only app, no database.
def client() -> Iterator[TestClient]:
    from app.main import create_app

    with TestClient(create_app(make_settings())) as c:
        yield c


def test_healthz_is_liveness(client: TestClient) -> None:
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz_reports_503_without_a_database(client: TestClient) -> None:
    r = client.get("/readyz")
    assert r.status_code == 503
    body = r.json()
    assert body["database"] is False
    assert body["migration_head"] is None


def _db_url() -> str | None:
    """Use only the disposable local Postgres test database, never .env DATABASE_URL."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    env = Path(__file__).resolve().parents[2] / ".env"
    if not env.exists():
        return None
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("TEST_DATABASE_URL="):
            return line.split("=", 1)[1].strip()
    return None


@pytest.mark.slow
def test_readyz_reports_200_against_a_real_database() -> None:
    """slow: needs a live Postgres (local container) with migrations applied."""
    url = _db_url()
    if not url:
        pytest.skip("no DATABASE_URL in .env or the environment")
    from app.db import event_loop_factory
    from app.main import create_app

    # TestClient runs the app on its own loop; on Windows that loop must be a
    # selector loop for psycopg's async mode (see `app.db.event_loop_factory`).
    client = TestClient(
        create_app(make_settings(database_url=url)),
        backend_options={"loop_factory": event_loop_factory()},
    )
    with client as c:
        r = c.get("/readyz")
        assert r.status_code == 200, r.text
        assert r.json()["database"] is True
        assert r.json()["status"] == "ok"


def test_request_id_header_is_generated(client: TestClient) -> None:
    r = client.get("/healthz")
    rid = r.headers.get("X-Request-ID")
    assert rid and len(rid) == 32


def test_request_id_header_is_propagated(client: TestClient) -> None:
    r = client.get("/healthz", headers={"X-Request-ID": "a" * 32})
    assert r.headers["X-Request-ID"] == "a" * 32


def test_redact_masks_bearer_tokens() -> None:
    assert REDACTED in redact("token is Bearer abc123.def456 here")
    assert "abc123.def456" not in redact("token is Bearer abc123.def456 here")


def test_redact_masks_credential_assignments() -> None:
    for line in ("password=hunter2", "secret: 'abc'", "token=xyz987"):
        out = redact(line)
        assert REDACTED in out
    assert "hunter2" not in redact("password=hunter2")


def test_redact_hides_private_urls() -> None:
    result = redact('HTTP Request: GET https://example.org/private?key=secret123 "HTTP/1.1 200 OK"')
    assert "example.org" not in result
    assert "secret123" not in result
    assert REDACTED in result


def test_redact_leaves_normal_log_lines_alone() -> None:
    line = "source rss fetched 12 items in 3.2s"
    assert redact(line) == line


def test_log_lines_are_structured_json_with_request_id() -> None:
    formatted: list[str] = []

    class CaptureHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            formatted.append(self.format(record))

    handler = CaptureHandler()
    handler.setFormatter(_JsonFormatter())

    setup_logging()
    logger = logging.getLogger("test.app")
    logger.addHandler(handler)
    try:
        request_id_var.set("b" * 32)
        logger.info("hello world")
    finally:
        logger.removeHandler(handler)

    assert len(formatted) == 1
    out = formatted[0]
    assert "hello world" in out
    assert "b" * 32 in out
    parsed = json.loads(out)  # structured JSON, not a plain line
    assert parsed["request_id"] == "b" * 32


def test_json_log_safely_reports_exception_and_redacts_formatted_arguments() -> None:
    try:
        raise ValueError("private article text password=secret123")
    except ValueError:
        import sys

        record = logging.LogRecord(
            "app.worker",
            logging.ERROR,
            __file__,
            1,
            "compose failed token=%s",
            ("secret123",),
            sys.exc_info(),
        )
    output = _JsonFormatter().format(record)
    data = json.loads(output)
    assert "secret123" not in output
    assert "private article text" not in output
    assert data["exception"]["type"] == "ValueError"
    assert any(
        frame["function"]
        == "test_json_log_safely_reports_exception_and_redacts_formatted_arguments"
        for frame in data["exception"]["frames"]
    )


def test_redaction_filter_handles_formatted_credentials() -> None:
    record = logging.LogRecord(
        "app.worker", logging.INFO, __file__, 1, "token=%s", ("secret123",), None
    )
    assert _RedactionFilter().filter(record)
    output = _JsonFormatter().format(record)
    assert "secret123" not in output
    assert REDACTED in output


def test_worker_refuses_to_start_without_env_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(RUN_WORKER_ENV, raising=False)
    with pytest.raises(SystemExit) as e:
        worker_main()
    assert RUN_WORKER_ENV in str(e.value)


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_worker_registers_the_plugin_host() -> None:
    loaded, skipped = register_plugins(REPO_ROOT / "plugins", None)
    assert [p.manifest.id for p in loaded] == [
        "all_events",
        "anilist",
        "google_news",
        "rss",
        "spotify",
        "substack",
        "web_recipe",
        "youtube",
    ]
    assert skipped == []
