"""HTTP request spans: default on, one row per request, bounded cardinality.

`TDT_TELEMETRY_DIR` on the API puts every request into the same store the worker
writes job spans to, so "what is slow in the product?" is `observe report
product-latency`. Telemetry is on by default (`harness-local/performance`);
`TDT_TELEMETRY=false` turns it off and stays free: no directory, no recorder,
no middleware, no SQL listener, no file.

The span is what a reader of `product-latency` feels: which route (the
*template*, never the raw path or an id), how long it took, how many queries it
needed, how many rows those queries returned and how many bytes went back.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from app.config import Settings

DEAD_URL = "postgresql://user:pass@localhost:1/nodb"  # port 1: connection refused
VALID_KEY = "k" * 32
EDITION_A = "11111111-1111-4111-8111-111111111111"
EDITION_B = "22222222-2222-4222-8222-222222222222"


def make_settings(**overrides: object) -> Settings:
    base: dict = {"database_url": DEAD_URL, "secrets_key": VALID_KEY}
    base.update(overrides)
    return Settings(**base)


def _db_url() -> str | None:
    """Only the disposable local Postgres test database, never .env DATABASE_URL."""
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


def span_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.duckdb"))


def read_spans(directory: Path) -> list[dict]:
    """Every product span the recorder wrote under ``directory``."""
    spans: list[dict] = []
    for path in span_files(directory):
        conn = duckdb.connect(str(path), read_only=True)
        try:
            cursor = conn.execute(
                "SELECT span_id, method, route, status, duration_ms, query_count,"
                " rows_returned, response_bytes, ended_unix_ms FROM product_spans"
                " ORDER BY ended_unix_ms, span_id"
            )
            names = [found[0] for found in cursor.description or []]
            spans.extend(dict(zip(names, row, strict=True)) for row in cursor.fetchall())
        finally:
            conn.close()
    return spans


@pytest.fixture()
def perf_dir() -> Iterator[Path]:
    """A short private directory: the recorder's Unix socket caps the path length."""
    with tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp")) as name:
        yield Path(name)


def test_master_off_writes_nothing(perf_dir: Path) -> None:
    """Disabled is a choice and leaves no trace: no file, same response."""
    from app.main import create_app

    with TestClient(create_app(make_settings(telemetry=False, telemetry_dir=str(perf_dir)))) as client:
        response = client.get("/healthz")
        assert response.json() == {"status": "ok"}
    assert span_files(perf_dir) == [] and list(perf_dir.iterdir()) == []


def test_request_writes_one_span_naming_the_route_template(perf_dir: Path) -> None:
    from app.main import create_app

    with TestClient(create_app(make_settings(telemetry_dir=str(perf_dir)))) as client:
        response = client.get("/healthz")
        missing = client.get("/no-such-page")
    assert response.json() == {"status": "ok"}  # enabled changes no body
    assert "X-Request-ID" in response.headers  # ... and no header

    spans = read_spans(perf_dir)
    assert len(spans) == 2, spans
    health = [span for span in spans if span["route"] == "/healthz"]
    assert len(health) == 1
    span = health[0]
    assert span["method"] == "GET"
    assert span["status"] == 200
    assert span["duration_ms"] > 0
    assert span["query_count"] == 0  # /healthz touches no table
    assert span["response_bytes"] == len(response.content)
    assert missing.status_code == 404
    # A raw path never reaches the store: unmatched requests share one name.
    assert {span["route"] for span in spans} == {"/healthz", "/{unmatched}"}


def test_path_ids_collapse_to_the_template(perf_dir: Path) -> None:
    """The whole point of a template: two editions are ONE row in a group-by."""
    from app.main import create_app

    with TestClient(create_app(make_settings(telemetry_dir=str(perf_dir)))) as client:
        first = client.get(f"/v1/editions/{EDITION_A}/cuts")
        second = client.get(f"/v1/editions/{EDITION_B}/cuts")
    assert first.status_code == second.status_code  # same route, same answer

    routes = {span["route"] for span in read_spans(perf_dir)}
    assert routes == {"/v1/editions/{edition_id}/cuts"}, routes


@pytest.mark.slow
def test_readyz_counts_the_queries_the_request_ran(perf_dir: Path) -> None:
    """slow: needs a live Postgres. A real request must count its own queries."""
    url = _db_url()
    if not url:
        pytest.skip("no TEST_DATABASE_URL in .env or the environment")
    from app.main import create_app

    app = create_app(make_settings(database_url=url, telemetry_dir=str(perf_dir)))
    with TestClient(app) as client:
        assert client.get("/readyz").status_code in (200, 503)  # head may differ
    spans = [span for span in read_spans(perf_dir) if span["route"] == "/readyz"]
    assert len(spans) == 1
    # Rows may be zero (no alembic_version yet); the statement count may not.
    assert spans[0]["query_count"] >= 1
    assert spans[0]["rows_returned"] >= 1  # SELECT 1 returns one row
