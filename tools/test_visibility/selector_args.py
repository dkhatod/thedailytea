"""Argument parsing for the shadow selector command."""

from __future__ import annotations

import sys


def parse_args(
    args: list[str], usage: str
) -> tuple[str, str | None, str, bool, bool, bool, str | None] | None:
    """(--base, --head, --pr, --json, --record, --fixture-closure-preview, manifest)."""
    values: dict[str, str | None] = {
        "base": None,
        "head": None,
        "pr": "local",
        "manifest": None,
    }
    flags = {
        "--base": "base",
        "--head": "head",
        "--pr": "pr",
        "--collection-manifest": "manifest",
    }
    as_json = record = preview = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--json":
            as_json = True
            i += 1
        elif arg == "--record":
            record = True
            i += 1
        elif arg == "--fixture-closure-preview":
            preview = True
            i += 1
        elif arg in flags and i + 1 < len(args):
            values[flags[arg]] = args[i + 1]
            i += 2
        elif arg.startswith("--head=") and arg[len("--head=") :]:
            values["head"] = arg[len("--head=") :]
            i += 1
        else:
            print(usage, file=sys.stderr)
            return None
    if values["base"] is None:
        print(usage, file=sys.stderr)
        return None
    return (
        values["base"],
        values["head"],
        values["pr"] or "local",
        as_json,
        record,
        preview,
        values["manifest"],
    )
