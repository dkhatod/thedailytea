"""The agent-route contract: measured, named, or a usage error.

Every route must leave an agent knowing the outcome. The owner's audit found
five routes that exited 0 with nothing measured -- an empty digest, an empty
brief, a bare `pr-comment` marker block, a `friction` run that filed nothing
-- each indistinguishable from a healthy lake with nothing in it. So:

- a read route with no lake is rc 2 and names the file it looked for;
- a read route with a lake and zero rows says ``nothing to report: 0 rows
  from <lake>`` and exits 0 (that is a measurement, not a guess);
- a write route that filed nothing is rc 2: it must never look like work;
- a route that exits 0 prints one `_Source:` line (the lake, its run count,
  and the rows it printed), so no reader has to guess which file answered.

Adding a route stays one ``agentloop.ROUTES`` entry: the contract is here,
not in each handler, and `test_visibility_routes_contract` enumerates
COMMANDS + ROUTES so a new route cannot ship without it.
"""

from __future__ import annotations

import sys
from contextlib import suppress
from pathlib import Path

from .provenance import (
    lake_path_text,
    measured_runs,
    no_lake_route,
    output_rows,
    with_source,
)

__all__ = ["dispatch"]


def dispatch(argv: list[str], usage: str) -> int:
    """Run one route from ``agentloop.ROUTES`` under the contract above."""
    try:
        from .agentloop import ROUTES
    except Exception:
        print(usage, file=sys.stderr)
        return 2
    spec = ROUTES.get(argv[0])
    if spec is None:
        print(usage, file=sys.stderr)
        return 2
    rest = argv[1:]
    kwargs: dict[str, object] = {
        "files": [a for a in rest if not a.startswith("--")] or None,
        "dry_run": "--dry-run" in rest,
        "post": "--post" in rest,
    }
    for flag, key in (("--pr", "pr"), ("--min-seen", "min_seen")):
        if flag in rest:
            try:
                kwargs[key] = int(rest[rest.index(flag) + 1])
            except (ValueError, IndexError):
                print(usage, file=sys.stderr)
                return 2
    name = argv[0]
    lake = lake_path_text()
    runs = measured_runs()  # one read: this lake's size is the row-count story
    # A read route without a lake used to print "none recorded" and exit 0:
    # indistinguishable from a healthy lake with nothing in it.
    if spec.write_mode == "read" and not Path(lake).is_file():
        print(no_lake_route(name, lake), file=sys.stderr)
        return 2
    # A write route with nothing to write is the worst of the set: it looks
    # like it did something. `pr-comment` needs a run to diff or a PR to post to.
    if name == "pr-comment" and "--pr" not in rest and runs == 0:
        print(
            f"observer error: pr-comment has no --pr and the lake at {lake} holds"
            " 0 runs; nothing to comment. Pass --pr <number>, or record a run first.",
            file=sys.stderr,
        )
        return 2
    try:
        result = spec.handler(**kwargs)
    except Exception as exc:
        print(f"observer error: route {name} failed: {exc}", file=sys.stderr)
        return 2
    from .lake import record_report_usage

    with suppress(Exception):
        record_report_usage("route", name, via="cli")
    # What the route printed, so "0 rows" can be said out loud and counted.
    rows: int | None = None
    if isinstance(result, str):
        body = result if result.endswith("\n") else result + "\n"
        rows = output_rows(result)
    elif isinstance(result, list):
        body = "".join(f"{item}\n" for item in result)
        rows = len(result)
    else:
        body = ""  # the handler already wrote to stdout (pr-comment's writer)
    if rows == 0:
        if spec.write_mode == "read":
            body += f"\n_nothing to report: 0 rows from {lake} (runs={runs})._\n"
        else:
            print(
                f"observer error: nothing filed: 0 rows from {lake} ({name})."
                " Record runs (`observe run ...`) or lower the threshold, then retry.",
                file=sys.stderr,
            )
            return 2
    facts = f"runs={runs}" + ("" if rows is None else f" rows={rows}")
    sys.stdout.write(with_source(body, lake, facts))
    return int(result) if isinstance(result, int) else 0
