#!/usr/bin/env python3
"""Scaffold readiness check for the Foundation sub-project.

`make verify-fast` and `verify-full` describe the finished CI shape
(docs/ARCHITECTURE.md §13). Until each piece exists, the loop must be red for a
*honest* reason, not because a tool was handed a missing path.

This script checks which pieces exist and reports what is missing per Makefile
target. It exits non-zero while anything is missing. Delete a check from the
table below when the corresponding step lands.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# (label, path, owning step from harness/tasks/active/PLAN-foundation.md)
PIECES: list[tuple[str, str, str]] = [
    # step 1 — tooling
    ("pyproject.toml", "pyproject.toml", "step 1"),
    ("uv.lock", "uv.lock", "step 1"),
    # step 2 — config
    ("backend/app/config.py", "backend/app/config.py", "step 2"),
    # step 3 — db + alembic
    ("backend/app/db.py", "backend/app/db.py", "step 3"),
    ("alembic.ini", "alembic.ini", "step 3"),
    ("backend/migrations/env.py", "backend/migrations/env.py", "step 3"),
    ("scripts/migrate.py", "scripts/migrate.py", "step 3"),
    # step 4 — first migration
    ("backend/migrations/versions/", "backend/migrations/versions", "step 4"),
    # step 5-7 — plugin sdk + host + first-party plugin
    ("backend/app/plugins/sdk.py", "backend/app/plugins/sdk.py", "step 5"),
    ("backend/app/plugins/manifest.py", "backend/app/plugins/manifest.py", "step 6"),
    ("backend/app/plugins/host.py", "backend/app/plugins/host.py", "step 6"),
    ("plugins/rss/plugin.toml", "plugins/rss/plugin.toml", "step 7"),
    # step 8 — import-linter contracts
    ("import-linter config", "importlinter.ini", "step 8"),
    # step 9 — entry points
    ("backend/app/main.py", "backend/app/main.py", "step 9"),
    ("backend/app/worker.py", "backend/app/worker.py", "step 9"),
    # step 10-11 — auth + tests
    ("backend/app/core/auth/", "backend/app/core/auth", "step 10"),
    ("backend/tests/", "backend/tests", "step 11"),
    # step 12 — containers
    ("compose.yaml", "compose.yaml", "step 12"),
    ("backend/Dockerfile", "backend/Dockerfile", "step 12"),
    # step 13 — frontend + contract
    ("frontend/package.json", "frontend/package.json", "step 13"),
    ("scripts/export_openapi.py", "scripts/export_openapi.py", "step 13"),
    ("scripts/validate_catalog.py", "scripts/validate_catalog.py", "step 13"),
    ("scripts/validate_layouts.py", "scripts/validate_layouts.py", "step 13"),
    ("openapi.json", "openapi.json", "step 13"),
    (".github/workflows/", ".github/workflows", "step 13"),
]

# Which pieces each Makefile target needs before it can run at all.
TARGETS: dict[str, list[str]] = {
    "verify-fast": [
        "pyproject.toml",
        "backend/app/config.py",
        "backend/app/main.py",
        "backend/tests/",
        "import-linter config",
        "frontend/package.json",
    ],
    "verify-full": [
        "compose.yaml",
        "backend/Dockerfile",
        "scripts/export_openapi.py",
        "openapi.json",
    ],
    "docs": [
        "scripts/export_openapi.py",
        "scripts/validate_catalog.py",
        "scripts/validate_layouts.py",
        "frontend/package.json",
    ],
}


def main(argv: list[str]) -> int:
    wanted = argv[1:] or sorted(TARGETS)
    unknown = [t for t in wanted if t not in TARGETS]
    if unknown:
        print(f"unknown target(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"known: {', '.join(sorted(TARGETS))}", file=sys.stderr)
        return 2

    present = {label for label, rel, _ in PIECES if (ROOT / rel).exists()}
    missing = [(label, step) for label, rel, step in PIECES if not (ROOT / rel).exists()]

    print(f"Foundation scaffold: {len(present)}/{len(PIECES)} pieces present")

    failed = False
    for target in wanted:
        gap = [(lbl, step) for lbl, step in missing if lbl in TARGETS[target]]
        if gap:
            failed = True
            print(f"\n{target}: NOT READY ({len(gap)} missing)")
            for lbl, step in gap:
                print(f"  - {lbl:<36} ({step})")
        else:
            print(f"\n{target}: ready")

    if missing:
        print("\nAll missing pieces, by step:")
        for step in sorted({s for _, s in missing}, key=lambda s: int(s.split()[1])):
            labels = [lbl for lbl, s in missing if s == step]
            print(f"  {step:<8} {', '.join(labels)}")

    if failed:
        print(
            "\nThis is expected while the Foundation plan is unfinished. See\n"
            "harness/tasks/active/PLAN-foundation.md for the ordered steps.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
