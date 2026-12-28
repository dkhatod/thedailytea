"""The `observe affected` command: nodeids on stdout, the honesty lines on stderr.

Split from `cli.py` for the ceiling and for a real boundary: `cli.py` is the
dispatch table (one entry per verb, lazy imports so `observe run` never pays
for the lake), while this module owns one verb's whole contract -- what it
prints on stdout (pipeable nodeids, or `--json`), what it says on stderr
(mode, the graph's build, the escape rate, the import closure's depth and
cap), and the one flag that writes (`--record`).

The three stderr lines exist because a shadow-mode selection is only as
honest as the numbers printed next to it: `mode=fallback` says the coverage
it wanted was missing, `graph: 17 … of 1241 recordable (1.4 %)` says how
little of the repository the selection could see, and `escapes: …` says how
often a recorded selection was already wrong. A skip decided from a 1.4 %
graph without those lines reads as a verdict.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from .impact_numbers import escape_line, escape_report, graph_line, graph_size
from .provenance import dirty_tree_warning, lake_path_text
from .selector import record_selection, select_tests


def _parse(args: list[str], usage: str) -> tuple[str, str | None, str, bool, bool, bool] | None:
    """(--base, --head, --pr, --json, --record, --fixture-closure-preview) or ``None``."""
    base: str | None = None
    head: str | None = None
    pr = "local"
    as_json = False
    record = False
    preview = False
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
        elif arg in ("--base", "--pr", "--head") and i + 1 < len(args):
            if arg == "--base":
                base = args[i + 1]
            elif arg == "--head":
                head = args[i + 1]
            else:
                pr = args[i + 1]
            i += 2
        elif arg.startswith("--head=") and arg[len("--head=") :]:
            head = arg[len("--head=") :]
            i += 1
        else:
            print(usage, file=sys.stderr)
            return None
    if base is None:
        print(usage, file=sys.stderr)
        return None
    return base, head, pr, as_json, record, preview


def _repo_root() -> Path:
    root = Path.cwd()
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if top.returncode == 0 and top.stdout.strip():
        return Path(top.stdout.strip())
    return root


def affected_command(args: list[str], usage: str) -> int:
    """Shadow-mode selection: print nodeids (pipeable), or --json; --record logs it."""
    from .lake import connect

    parsed = _parse(args, usage)
    if parsed is None:
        return 2
    base, head, pr, as_json, record, preview = parsed
    root = _repo_root()
    conn = connect(read_only=not record)
    try:
        selection = select_tests(
            conn, base, head_sha=head, root=root, fixture_closure_preview=preview
        )
        if record:
            record_selection(conn, selection, pr)
        size = graph_size(conn, root)
        # Scoring writes back onto selection rows, so it only runs on the
        # writable connection: the default read-only path computes the same
        # numbers without touching the shared lake.
        escapes = escape_report(conn, persist=record)
    except Exception as exc:
        print(f"observer error: affected failed: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    if not selection.changed_files:
        warning = dirty_tree_warning(root, base, selection.head)
        if warning:
            print(warning, file=sys.stderr)
    if as_json:
        print(
            json.dumps(
                {
                    "lake": lake_path_text(),
                    "mode": selection.mode,
                    "base": selection.base,
                    "head": selection.head,
                    "changed_files": selection.changed_files,
                    "selected": [
                        {"nodeid": nid, "reasons": selection.selected[nid]}
                        for nid in selection.nodeids()
                    ],
                    "uncovered_changed": selection.uncovered_changed,
                    "stats": selection.stats,
                    "graph": size,
                    "escapes": escapes,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        # Plain mode stays pipeable on stdout; the honesty lines go to
        # stderr so a degraded selection cannot pass as coverage-backed
        # when piped.
        stale = "true" if selection.stats.get("stale_coverage") else "false"
        usable = "true" if selection.stats.get("coverage_usable") else "false"
        print(
            f"_Source: {lake_path_text()} — mode={selection.mode}"
            f" stale={stale} coverage_usable={usable}.",
            file=sys.stderr,
        )
        print(graph_line(size), file=sys.stderr)
        print(escape_line(escapes), file=sys.stderr)
        depth = selection.stats.get("import_closure_depth") or 0
        if depth:
            cap = selection.stats.get("import_closure_max_depth_cap")
            line = f"import closure: depth {depth} of cap {cap}"
            # why: breadth pair names the closure answer against the lake's tests · E2 climb
            known = selection.stats.get("universe") or 0
            found = selection.stats.get("import_closure_nodeids") or 0
            new = selection.stats.get("import_closure_discovered") or 0
            if known:
                line += f" · {found} of {known} nodeids ({100 * found / known:.1f} %)"
            if new:
                line += f" + {new} the lake has never run"
            print(line + ".", file=sys.stderr)
        cap_hit = selection.stats.get("import_closure_cap_hit") or []
        if cap_hit:
            capped = selection.stats.get("import_closure_max_depth_cap")
            print(
                f"import closure: cap hit at {capped} edges — {len(cap_hit)} module(s)"
                f" reach a changed module deeper and were NOT selected:"
                f" {', '.join(cap_hit)}",
                file=sys.stderr,
            )
        for nid in selection.nodeids():
            print(nid)
    return 0
