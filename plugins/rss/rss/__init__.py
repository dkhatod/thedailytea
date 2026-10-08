"""RSS / Atom feed plugin — first-party, operator-trusted (docs/plugins.md).

Step 7 of TASK-0001-foundation ships this skeleton. `fetch` returns a typed
failure; sub-project 2 fills in the real implementation.

This module may import `app.plugins.sdk` and nothing else (AGENTS.md
hard invariant: plugin boundary, enforced by import-linter). The
host executes it in-process with `backend/` on `sys.path`.
"""

from __future__ import annotations

from app.plugins.sdk import FetchResult, TypedFailure


async def fetch(ctx, config: dict[str, object]) -> FetchResult:
    """Step 7 stub: the loader works, the fetch is not implemented yet."""
    return TypedFailure("unreachable", "rss fetch not implemented (sub-project 2)")
