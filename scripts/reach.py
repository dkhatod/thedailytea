"""`reach`: which test files a change can reach, which it cannot, and what it cannot say.

    python scripts/reach.py --base origin/main           # the three lists, with counts
    python scripts/reach.py --base origin/main --json    # the same, structured
    python scripts/reach.py --base origin/main --explain backend/tests/test_walk.py
    python scripts/reach.py --escapes --lake <path>      # escape rate over recorded changes
    python scripts/reach.py --global                     # the inputs that decide everything

Why this exists. The shadow selector (`affected`) prints the nodeids it would run; it cannot tell
you, per test *file*, whether the file is reached, safely skipped, or simply invisible to its
evidence. On this repository it is also **wrong in the dangerous direction**: measured on three real
commits that touched one global input each, a `pyproject.toml` or root `conftest.py` change selects
57 of 5,517 nodeids -- exactly the always-core `[seam_checks]` set, while the diff's own code file
is invisible (`.toml` fails `_is_code`, a root `conftest.py` matches no desk). So this tool never
reports "safe" where the selector merely had no evidence: files under a changed global input, and
every file the selector excludes but a static import chain reaches, are `unknown`.

The three lists partition *every python test file on disk*, re-derived by `git ls-files` rather than
from the lake, so a file the selector has never seen still has to be accounted for. `excluded`
carries its own strength: `proved` means both objective channels were available and found nothing;
`heuristic` means only the filename-desk hint declined, which is the honest reading of a cold lake.
`reach_partition.py` decides the partition; `reach_lake.py` measures a past change and its escape
rate; this module prints, parses arguments and owns the exit contract.

Exit codes: 0 measured; 2 unmeasurable or usage (unknown ref, no lake, empty sample, unknown
`--explain` target) -- the repo's one meaning; 4 the partition contradicts itself (a file missing
from the lists, or counted twice). `affected` exits 0 on an unknown base with the 57 always-core
nodeids, which reads as a clean selection; `reach` refuses.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "harness" / "bin"
# REPO at the front, then `scripts`, then `harness/bin` APPENDED: `harness/bin/harness.py` is a
# script named `harness`, so putting that directory first shadows the `harness` package and
# `from harness.core import proc` dies with "'harness' is not a package" (13 Dec; the move to
# harness/tdt_test_visibility/ makes this ordering unnecessary).
for _path in (BIN, REPO / "scripts", REPO):  # inserted at 0 in reverse, so REPO ends up first
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from reach_lake import escapes, global_inputs  # noqa: E402  # pyrefly: ignore[missing-import]
from reach_partition import (  # noqa: E402  # pyrefly: ignore[missing-import]
    CHANNELS,
    Reach,
    Unmeasurable,
    _git,
    _lake_files,
    partition,
)
from tdt_test_visibility import lake as lake_mod  # noqa: E402
from tdt_test_visibility import selector  # noqa: E402

EXIT_MEASURED = 0
EXIT_UNMEASURABLE = 2
EXIT_INCOMPLETE = 4


def _render(reach: Reach, show_all: bool) -> str:
    basis, counts = reach.basis, reach.counts()
    lines = [
        f"reach: {basis['base']}..{basis['head']}  mode={basis['mode']}"
        f" head={basis.get('head_kind', 'given')}"
        f" stale={str(basis['stale_coverage']).lower()}"
        f" coverage={'usable' if basis['coverage_usable'] else 'unavailable'}"
        f" changed={len(basis['changed_files'])} file(s)",
        f"partition: {counts['total']} python test file(s) = selected {counts['selected']}"
        f" + excluded {counts['excluded']} + unknown {counts['unknown']}",
        f"  excluded strength: proved {counts['proved']} (import graph parsed and usable"
        f" coverage both declined) / heuristic {counts['heuristic']} (desk hint only)"
        f"  - a gate may skip the proved ones, not the heuristic ones",
    ]
    for status in ("selected", "unknown"):
        group = sorted(
            (e for e in reach.entries.values() if e.status == status), key=lambda e: e.path
        )
        lines.append("")
        lines.append(f"{status} ({len(group)})")
        for entry in group:
            lines.append(f"  {entry.path}  {entry.reasons[0] if entry.reasons else '-'}")
    unknown = counts["unknown_by_reason"]
    if unknown:
        lines.append("  by reason: " + " · ".join(f"{k} {v}" for k, v in sorted(unknown.items())))
    excluded = [e for e in reach.entries.values() if e.status == "excluded"]
    if excluded:
        lines.append("")
        lines.append(f"excluded ({len(excluded)}) - the list a selector would skip")
        if show_all:
            for entry in sorted(excluded, key=lambda e: e.path):
                lines.append(f"  {entry.path}  {entry.strength}:{entry.reasons[0]}")
        else:
            grouped: dict[str, list[str]] = {}
            for entry in excluded:
                grouped.setdefault(f"{entry.strength}:{entry.reasons[0]}", []).append(entry.path)
            for key in sorted(grouped):
                lines.append(f"  {key}  {len(grouped[key])} file(s)  [--all lists them]")
    outside = basis["outside_selector"]
    if outside["count"]:
        lines.append("")
        lines.append(
            f"outside this selector: {outside['count']} {outside['kind']}"
            f" (e.g. {', '.join(outside['examples'])})"
        )
    if basis.get("untracked"):
        lines.append("")
        lines.append(
            f"untracked test file(s) not analysed ({len(basis['untracked'])}): "
            + ", ".join(basis["untracked"][:3])
            + " - git has no blob for them, so no ref-based diff can reach them; run them"
        )
    if basis["global_inputs"]:
        lines.append("")
        lines.append(
            "global input(s) changed: "
            + ", ".join(basis["global_inputs"])
            + " -> their whole scope is unknown, because today's selector selects none of it"
        )
    if reach.problems:
        lines.extend(["", *(f"PROBLEM: {p}" for p in reach.problems)])
    return "\n".join(lines)


def _explain(reach: Reach, target: str) -> str:
    entry = reach.entries.get(target)
    if entry is None:
        raise KeyError(target)
    lines = [f"{target}", f"  status: {entry.status}"]
    if entry.strength:
        lines.append(f"  strength: {entry.strength}")
    for reason in entry.reasons:
        lines.append(f"  reason: {reason}")
    channels = entry.detail.get("channels") or {}
    lines.append("  channels:")
    for name, question in CHANNELS:
        lines.append(f"    {name}: {channels.get(name, 'not consulted')}   ({question})")
    lines.append(
        f"    recorded: {channels.get('recorded', 'unknown')} (a run in the lake names it)"
    )
    if entry.detail.get("nodeids"):
        lines.append(f"  selector selected: {', '.join(entry.detail['nodeids'][:5])}")
    return "\n".join(lines)


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="reach", description="which test files a change can reach, and what it cannot"
    )
    parser.add_argument("--base", help="ref to diff against (e.g. origin/main)")
    parser.add_argument(
        "--head",
        help="ref or sha to diff to (default: the working tree, tracked edits included; untracked "
        "files are named but not analysed, because the selector diffs refs)",
    )
    parser.add_argument("--root", help="repository root (default: git toplevel of the cwd)")
    parser.add_argument("--lake", help="lake file (default: the observer's lake)")
    parser.add_argument("--json", action="store_true", help="structured output")
    parser.add_argument("--explain", metavar="FILE", help="why this one test file is selected")
    parser.add_argument("--all", action="store_true", help="list every excluded file, not groups")
    parser.add_argument("--escapes", action="store_true", help="escape rate over recorded changes")
    parser.add_argument("--global", dest="globals_", action="store_true", help="the global inputs")
    parser.add_argument("--limit", type=int, default=None, help="score at most N changes")
    return parser.parse_args(argv)


def _root(args: argparse.Namespace) -> Path:
    if args.root:
        return Path(args.root).resolve()
    code, out = _git(Path.cwd(), "rev-parse", "--show-toplevel")
    return Path(out.strip()).resolve() if code == 0 and out.strip() else Path.cwd()


def _lake_path(args: argparse.Namespace) -> Path:
    if args.lake:
        return Path(args.lake).resolve()
    return lake_mod.lake_path()


def _head_for(root: Path, head: str | None) -> tuple[str | None, str]:
    """(head ref for the diff, what it is). No --head means the working tree, not HEAD.

    A lane asks this question about edits it has not committed, so diffing to HEAD silently
    answers about the previous commit. `git stash create` builds a commit object from the tracked
    working tree without touching the tree, the index or any ref (`git stash list` stays as it
    was); untracked files cannot be expressed that way and are named in the report instead.
    """
    if head:
        return head, "given"
    code, status = _git(root, "status", "--porcelain", "--untracked-files=no")
    if code != 0 or not status.strip():
        return None, "HEAD (no tracked edits)"
    code, out = _git(root, "stash", "create")
    if code == 0 and out.strip():
        return out.strip(), "worktree (tracked edits via stash create)"
    return None, "HEAD (stash create failed, tracked edits NOT included)"


def _untracked(root: Path) -> list[str]:
    """Test files git does not track yet: they run, and no diff-based selector can see them."""
    code, out = _git(root, "ls-files", "--others", "--exclude-standard")
    if code != 0:
        return []
    return sorted(line.strip() for line in out.splitlines() if selector._is_test_file(line.strip()))


def _connect(lake_path: Path) -> Any:
    """Read-only. A missing --lake is unmeasurable; the default lake may legitimately be empty."""
    import duckdb

    if lake_path.is_file():
        return duckdb.connect(str(lake_path), read_only=True)
    if lake_path == lake_mod.lake_path():
        return lake_mod.connect(read_only=True)  # in-memory with schema, zero rows
    raise Unmeasurable(f"unmeasurable: no lake at {lake_path}")


def main(argv: list[str] | None = None) -> int:
    args = _parse(list(argv if argv is not None else sys.argv[1:]))
    root = _root(args)
    lake_path = _lake_path(args)
    try:
        if args.escapes:
            report = escapes(root, lake_path, args.limit)
            if args.json:
                print(json.dumps(report, indent=2, sort_keys=True, default=str))
            else:
                print(_render_escapes(report))
            return EXIT_MEASURED if report["sample"]["rate"] is not None else EXIT_UNMEASURABLE
        if args.globals_:
            conn = _connect(lake_path)
            try:
                rows = global_inputs(root, conn)
            finally:
                conn.close()
            if args.json:
                print(json.dumps({"global_inputs": rows}, indent=2, sort_keys=True, default=str))
            else:
                print(_render_globals(rows))
            return EXIT_MEASURED
        if not args.base:
            print("reach: --base is required to measure a change", file=sys.stderr)
            return EXIT_UNMEASURABLE
        head, head_kind = _head_for(root, args.head)
        conn = _connect(lake_path)
        try:
            selection = selector.select_tests(conn, args.base, head_sha=head, root=root)
            if selection.stats.get("git_error"):
                raise Unmeasurable(
                    f"unmeasurable: {selection.stats['git_error']} (base={args.base}"
                    f" head={args.head or 'the working tree'}); affected would print the"
                    " 57 always-core nodeids and exit 0 here"
                )
            reach = partition(selection, root, _lake_files(conn))
            reach.basis["head_kind"] = head_kind
            reach.basis["untracked"] = _untracked(root)
        finally:
            conn.close()
        if reach.problems:
            lines = [f"reach: PARTITION INCOMPLETE ({len(reach.problems)})"]
            lines.extend(f"  {problem}" for problem in reach.problems)
            lines.append(
                "a reach report that drops a file is the same lie class as a vacuous green"
            )
            print("\n".join(lines), file=sys.stderr)
            return EXIT_INCOMPLETE
        if args.explain:
            try:
                print(_explain(reach, args.explain))
            except KeyError:
                print(
                    f"reach: {args.explain} is not a python test file in this repository",
                    file=sys.stderr,
                )
                return EXIT_UNMEASURABLE
            return EXIT_MEASURED
        print(
            json.dumps(reach.as_json(), indent=2, sort_keys=True, default=str)
            if args.json
            else _render(reach, args.all)
        )
        return EXIT_MEASURED
    except Unmeasurable as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_UNMEASURABLE


def _render_escapes(report: dict[str, Any]) -> str:
    sample = report["sample"]
    verdict = (
        f"{sample['escaped']} of {sample['excluded_failures']} excluded failing nodeid(s) would"
        f" have been skipped - rate {sample['rate']:.1%}"
        if sample["rate"] is not None
        else f"UNMEASURABLE: {sample['why_no_rate']}"
    )
    lines = [
        f"escapes: {verdict}",
        f"sample: {sample['changes']} change(s) with recorded runs"
        f" ({sample['changes_available']} in the lake), {sample['excused']} excused as flaky or"
        f" same-signature, unit = {sample['unit']}",
        "",
    ]
    for row in report["changes"]:
        if not row["scored"]:
            lines.append(f"  {row['sha']}  not scored: {row['why']}")
            continue
        lines.append(
            f"  {row['sha']}  mode={row['mode']:8s} selected={row['selected_nodeids']:5d}"
            f"/{row['universe_nodeids']:5d} excluded-failing={row['excluded_failing_nodeids']:3d}"
            f" escaped={len(row['escaped_nodeids']):3d} rate={row['rate_nodeids']:.1%}"
        )
        for nodeid in row["escaped_nodeids"][:5]:
            lines.append(f"      {nodeid}")
        if len(row["escaped_nodeids"]) > 5:
            lines.append(f"      ... {len(row['escaped_nodeids']) - 5} more")
    return "\n".join(lines)


def _render_globals(rows: list[dict[str, Any]]) -> str:
    lines = ["global inputs - measured on the most recent real commit touching each", ""]
    for row in rows:
        if row["measured"]:
            scope = "this input alone" if row["input_alone"] else "with other files"
            lines.append(
                f"  {row['input']:28s} {row['commit']}  selected {row['selected']:5d}"
                f"/{row['universe']:5d} nodeids  mode={row['mode']}  ({scope})"
            )
        else:
            lines.append(f"  {row['input']:28s} unmeasured: no commit in this repo touches it")
        lines.append(f"      why: {row['why']}")
        lines.append(f"      a correct rule would select: {row['would_select']}")
        lines.append(f"      what would prove a selector change safe: {row['prove_safe']}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
