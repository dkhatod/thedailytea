"""Migration runner (§13).

§13: "Migrations run as a one-shot step before `api` and `worker` start, guarded
by a Postgres advisory lock." The lock matters because several containers can
start at once: without it, two of them racing `alembic upgrade head` can both
try to apply the same revision.

The lock logic lives in `app.migrations` so it is importable and testable. This
script is the thin CLI around it.

Usage:
    uv run python scripts/migrate.py            # upgrade to head
    uv run python scripts/migrate.py --check    # report status, change nothing
    uv run python scripts/migrate.py --revision <rev>

Exit codes: 0 success, 1 failure. Intended to gate container startup.

IMPORTANT: this connects on `DATABASE_DIRECT_URL`, not `DATABASE_URL`. A
transaction-mode pooler cannot hold a session-level advisory lock (§13), so
running this against a pooled URL would silently provide no protection.
`TEST_DATABASE_URL` is the test-suite pointer, not a migration target: it is
ignored so the disposable database can be migrated while it is exported.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from app.migrations import (  # noqa: E402
    ALEMBIC_INI,
    alembic_config,
    assert_direct_connection,
    run_migrations,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run migrations under an advisory lock.")
    parser.add_argument("--revision", default="head", help="Target revision (default: head).")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report the current revision and whether an upgrade is pending. Changes nothing.",
    )
    args = parser.parse_args(argv)

    if not ALEMBIC_INI.exists():
        print(f"[migrate] missing {ALEMBIC_INI}", file=sys.stderr)
        return 1

    from app.config import load_settings
    from app.db import create_sync_engine_from_settings

    os.environ.pop("TEST_DATABASE_URL", None)
    settings = load_settings()
    direct_url = str(settings.database_direct_url)
    assert_direct_connection(direct_url)

    config = alembic_config(ROOT)
    engine = create_sync_engine_from_settings(settings, url=direct_url)
    try:
        run_migrations(engine, config, revision=args.revision, check=args.check)
    finally:
        engine.dispose()

    return 0


if __name__ == "__main__":
    sys.exit(main())
