"""The committed `openapi.json` is what the app produces, checked locally.

CI's `make docs-drift` was the first place a stale artefact was ever seen: the
tables feature (`68b5dd6ea`, 10 Dec 2026) changed the curated block schema, and
`openapi.json` plus the generated TS client kept the old shape until the release
PR's backend job went red. `make docs-drift` cannot run in `verify-static` --
it shells out to `npx` for the TypeScript client, which is why CI wraps it in a
240 s timeout instead of a static-gate line -- so the spec half is pinned here:
no network, ~1 s, and `backend/tests` already runs inside `verify-fast`.

The client half is still CI-only: `openapi-typescript` is not a frontend
devDependency, so nothing local can regenerate `client.ts` without `npx`. A
fresh spec narrows it to "did you commit the client you just generated", which
`make docs-drift` reports in one line.
"""

from __future__ import annotations

import difflib

import pytest

from app.export_openapi import ROOT, build_spec, render


def stale_report(committed: str, fresh: str) -> str:
    """The first 24 lines of the drift plus the command that fixes it."""
    diff = difflib.unified_diff(
        committed.splitlines(),
        fresh.splitlines(),
        "committed/openapi.json",
        "regenerated",
        n=1,
        lineterm="",
    )
    return (
        "openapi.json is stale: a schema change landed without regenerating the pair.\n"
        + "\n".join(list(diff)[:24])
        + "\n\nFix: uv run python backend/app/export_openapi.py,"
        " regenerate the client, commit both."
    )


def test_build_spec_ignores_ambient_database_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    ci_url = "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea"
    monkeypatch.setenv("DATABASE_URL", ci_url)
    monkeypatch.setenv("DATABASE_DIRECT_URL", ci_url)
    monkeypatch.setenv("TEST_DATABASE_URL", ci_url.rsplit("/", 1)[0] + "/dailytea_test")
    spec = build_spec()
    assert "components" in spec


def test_committed_openapi_json_is_fresh() -> None:
    committed = (ROOT / "openapi.json").read_text(encoding="utf-8")
    fresh = render(build_spec())
    assert committed == fresh, stale_report(committed, fresh)


def client_names() -> tuple[str, list[str]]:
    """Every schema name and string-enum member the spec declares, as text.

    Read from the *produced* spec, never a hard-coded list: a test that carries its own copy of the
    expected names rots the day the schema moves, which is the defect it is meant to catch.
    """
    spec = build_spec()
    schemas = spec.get("components", {}).get("schemas") or {}
    names: list[str] = list(schemas)
    for schema in schemas.values():
        for member in (schema.get("enum") or []) if isinstance(schema, dict) else []:
            if isinstance(member, str):
                names.append(member)
    return (ROOT / "frontend/src/lib/api/generated/client.ts").read_text(encoding="utf-8"), names


def test_the_committed_client_names_every_schema_the_spec_declares() -> None:
    """The half `make docs-drift` alone could see, checked locally without the network.

    `client.ts` cannot be regenerated here (no `openapi-typescript` devDependency; CI shells to
    `npx` under a 240 s timeout), so byte equality is out of reach. But a stale client is *visible*
    one way: it does not contain the names the new spec declares. Measured on the real defect: the
    client the release actually shipped (`client.ts` at `2654a3cb9`) fails here with
    `missing (2): TableRow, promotional_mark`, which is the drift `docs-drift` saw ten days late.
    It narrows the CI-only surface; it does not replace `docs-drift`.
    """
    client, names = client_names()
    missing = sorted({name for name in names if name not in client})
    assert not missing, (
        "client.ts is stale: the spec declares names it does not carry\n"
        f"  missing ({len(missing)}): {', '.join(missing[:12])}\n"
        "Fix: make docs-drift (regenerates both), then commit the pair."
    )
