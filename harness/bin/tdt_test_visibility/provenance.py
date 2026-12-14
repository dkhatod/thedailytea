"""Which lake answered, and whether the answer measured anything.

Two quiet lies this module closes, both from one missing sentence:

- `TDT_VISIBILITY_HOME` names the *runs* directory and the lake is its
  sibling, so a home set to a lake path reads a different file one level up.
  Every surface that reads the lake therefore prints the file it read.
- A gate that measured nothing is not a pass. ``--strict`` "exits 1 on a
  breach", so with no lake, no runs or no matched rows the strictest mode was
  the only guaranteed green. :func:`nothing_measured` names the counts that
  make an exit 2 honest, following flake_hunt's convention.

The lake path is resolved through ``reports.lake_path`` -- the seam every
report already honours -- so one value answers for reports, SQL, `affected`
and the agent routes.
"""

from __future__ import annotations

import subprocess
from contextlib import suppress
from pathlib import Path

__all__ = [
    "dirty_tree_warning",
    "lake_path_text",
    "measured_runs",
    "no_lake_route",
    "nothing_measured",
    "output_rows",
    "with_source",
]

# Sections say "- none recorded" when they found nothing; that is the absence
# of a row, not a row, and counting it would turn "0 rows" into a small lie.
_ABSENCE_BULLET = "none recorded"


def lake_path_text() -> str:
    """The lake file these commands read, resolved at call time."""
    from .reports import lake_path

    try:
        return str(lake_path())
    except Exception:
        return "unresolved visibility.duckdb"


def measured_runs() -> int:
    """Runs in the lake: the size of the evidence behind a page.

    Read-only and never creates the lake: a missing file is 0 runs, which is
    exactly what a gate (or a reader) needs to know.
    """
    from .lake import connect

    try:
        conn = connect(read_only=True)
    except Exception:
        return 0
    try:
        return int(conn.execute("SELECT count(*) FROM runs").fetchone()[0])
    except Exception:
        return 0
    finally:
        with suppress(Exception):
            conn.close()


def nothing_measured(markdown: str) -> str | None:
    """Why `--strict` cannot pass here, or None when there is data to judge."""
    from .tablemd import measured_rows

    rows = measured_rows(markdown)
    runs = measured_runs()
    if rows and runs:
        return None
    return (
        f"observer error: nothing measured in {lake_path_text()}"
        f" (runs={runs} rows={rows}); --strict exits 2 when there is nothing to be"
        " strict about. Run the suite with the observer enabled, then retry."
    )


def output_rows(text: str) -> int:
    """How many items a route printed: list bullets plus table data rows."""
    from .tablemd import measured_rows

    bullets = sum(
        1
        for line in text.splitlines()
        if line.startswith(("- ", "* ")) and line[2:].strip().lower() != _ABSENCE_BULLET
    )
    return bullets + measured_rows(text)


def with_source(body: str, path: str, facts: str) -> str:
    """Put the page's one `_Source:` line where the reader looks for it.

    A body that already carries one (the report-backed routes render a report
    footer) gets it extended, never duplicated: one page, one `_Source:` line.
    A footer that could not name the file -- a report rendered from a
    connection the route opened is labelled "caller-supplied" -- is rewritten
    to name it, because the route is what resolved the path.
    """
    for line in body.splitlines():
        if line.startswith("_Source:"):
            head = line.rstrip("_").rstrip()
            if path and path not in head:
                head = f"_Source: {path}"
            return body.replace(line, f"{head} — {facts}._", 1)
    lead = body.rstrip("\n") + "\n\n" if body.strip() else ""
    return f"{lead}_Source: {path} — {facts}._\n"


def no_lake_route(name: str, path: str) -> str:
    """A read route with no lake has nothing to say, and must not say it anyway."""
    return (
        f"observer error: no lake at {path} — nothing to read, so {name} is not a"
        " verdict. Collect one with an observed run first (e.g. `observe run <stage>"
        "> -- <test command>`), then retry. TDT_VISIBILITY_HOME names the runs"
        " directory and the lake is its sibling."
    )


def dirty_tree_warning(root: Path, base: str, head: str | None) -> str | None:
    """Name a dirty tree when the diff is empty: two different questions.

    `--base HEAD` answers for the committed tree. With uncommitted edits the
    answer is byte-identical to "nothing changed" -- the red team read it as a
    clean tree while the tree was dirty. CI keeps computing what it computed;
    only the local answer gains the sentence it was missing.
    """
    try:
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    changed = [line for line in status.stdout.splitlines() if line.strip()]
    if status.returncode != 0 or not changed:
        return None
    return (
        f"observer warning: the {base}..{head or 'worktree'} diff is empty but the"
        f" working tree has {len(changed)} uncommitted change(s); this selection"
        " answers for the committed tree only; commit them, or pass the --base/--head"
        " that contain them, and run it again."
    )
