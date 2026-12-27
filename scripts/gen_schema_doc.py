#!/usr/bin/env python
"""Regenerate the DDL section of `docs/schema.md` from the live database.

Thin CLI delegate to `tools/schema_doc.py`, which owns the catalog fetch, the renderer and the
fail-closed gate. ADR-0004 (draft): the schema has one source of truth, and the hand-maintained DDL
in `docs/schema.md` had drifted; this command makes section 3 of that file generated, so the drift
cannot recur.

**Prose is preserved.** Sections 1, 2, 4 and 5 are hand-written explanation and are never touched.
Only the text between the `GENERATED-DDL` markers is replaced, and only section 3 lies between them.

Usage:

    uv run python scripts/gen_schema_doc.py                  # rewrite docs/schema.md
    uv run python scripts/gen_schema_doc.py --check          # exit 1 if it would change
    uv run python scripts/gen_schema_doc.py --fresh-db       # disposable DB at this tree's head
    uv run python scripts/gen_schema_doc.py --check --fresh-db

Fail-closed: the database must be reachable and at this tree's Alembic head. An unreachable or
unmigrated database is exit 2 NOT MEASURED (never a skipped pass); stale docs/schema.md is exit 1.
`--fresh-db` creates a disposable database on the configured server, migrates it from this tree's
migrations, reads it and drops it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import schema_doc  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Delegate argument parsing, the gate and its exit code to `tools/schema_doc.py`."""
    return schema_doc.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
