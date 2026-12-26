"""The committed `openapi.json` and TS client are what the app produces, checked locally.

CI's `make docs-drift` was the first place a stale artefact was ever seen: the tables feature
(`68b5dd6ea`, 10 Dec 2026) changed the curated block schema, and `openapi.json` plus the generated
TS client kept the old shape until the release PR's backend job went red. `make docs-drift` shells
out to `npx` for the TypeScript client, which is why CI wraps it in a 240 s timeout instead of a
static-gate line -- so the offline half is pinned here: no network, ~1 s, inside `verify-fast`.

Source PRs never commit the integration-owned pair (`tools/openapi_codegen.py`). Under a source
gate (`DERIVED_GATE_MODE=source`) these tests assert explicit UNKNOWN deferral and the manifest
ownership/immutability contract instead of grading exact bytes; integration, wave and land tips
must regenerate the pair with the manifest writer and fail closed when stale or offline. Direct
runs default to integration exactness, so a stale pair still fails here.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

import pytest

from app.export_openapi import ROOT, build_spec

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import openapi_codegen


def test_build_spec_ignores_ambient_database_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    ci_url = "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea"
    monkeypatch.setenv("DATABASE_URL", ci_url)
    monkeypatch.setenv("DATABASE_DIRECT_URL", ci_url)
    monkeypatch.setenv("TEST_DATABASE_URL", ci_url.rsplit("/", 1)[0] + "/dailytea_test")
    spec = build_spec()
    assert "components" in spec


def assert_pair_freshness(record_property: Callable[[str, object], None]) -> None:
    state, detail = openapi_codegen.disposition(ROOT)
    if state == "deferred":
        assert "UNKNOWN" in detail and "integration/wave" in detail, detail
        record_property("openapi_freshness", "UNKNOWN:deferred_to_integration_wave")
        print(detail)
        return
    assert state == "fresh", detail


def test_committed_openapi_json_is_fresh(record_property: Callable[[str, object], None]) -> None:
    """Integration asserts byte equality; source mode records explicit UNKNOWN deferral."""
    assert_pair_freshness(record_property)


def test_the_committed_client_names_every_schema_the_spec_declares(
    record_property: Callable[[str, object], None],
) -> None:
    """Integration asserts every declared name is present; source mode defers with UNKNOWN.

    The spec is read from the *produced* spec, never a hard-coded list, so the client check moves
    with the schema it asserts. A stale pair at an integration tip fails closed in both tests.
    """
    assert_pair_freshness(record_property)
