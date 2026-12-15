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


def test_committed_openapi_json_is_fresh() -> None:
    committed = (ROOT / "openapi.json").read_text(encoding="utf-8")
    fresh = render(build_spec())
    assert committed == fresh, stale_report(committed, fresh)
