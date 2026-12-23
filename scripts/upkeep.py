#!/usr/bin/env python
"""The maintainability ranking: headroom, churn, fan-in, owners, test contact, forecast.

`check_sizes` answers "is this file too big *now*". It never answers "when will it be, and who
pays". This page answers both from sources that already exist, and prints the formula so a reader
can argue with a row instead of trusting it:

    risk = clip( churn/10 x (lines/ceiling) x (1 + fan_in/10) x (1 if contact in {none, unknown}
                 else 0.5), 0, 1 )

**Forecast**, because "churn 12 and 99 % of budget" is a feeling until it has a date. With at least
`MIN_TREND_COMMITS` commits inside the window, the net lines per commit (git's own `--numstat`,
added minus deleted) times the observed commit rate gives weeks until the budget is reached:
`(budget - lines) / (net_per_commit x commits_per_week)`. Fewer than three commits, a shrinking
file or a Missing window all print **`no trend`** rather than a slope invented from one point. The
window is measured, not assumed: the rate divides by the age of the oldest commit inside it, so
`--since 1 day` cannot silently reuse a 90-day rate.

**Test contact comes from the lake, never from a filename.** A file called `test_x.py` proves that
somebody hoped; `test_coverage.source_file` joined to `run_blobs` proves that a run *executed* this
exact blob. So a module reads `3 tests` only when a recorded run covered it and the blob git holds
for it today is the blob that run recorded; `stale` when the run covered an older blob; `none` when
a blob-recording run exists and never touched it; and `unknown (no lake run recorded a blob)`
otherwise. Unknown is never printed as zero, and never as coverage.

**Fan-in** is the number of files that import a module, read from `scripts/concepts.py`'s
tracked-text import graph (the same index `make concepts` and `make lanes` consult). The upkeep
brief points at the impact gate's graph; that branch is not on this base, so the provenance is
printed and a page from a tree with no graph says `fan-in: NOT MEASURED` instead of ranking on a
zero.

**An orphan is a proposal, never a deletion.** It needs all three facts *measured*: no owner (nobody
touched it three times in 90 days), no test contact (`none`, not `unknown`), and no reader (fan-in
0, not unmeasured). The audit decides; this page only names them with their last touch.

Refuses, rather than crashing, when there is no git history: churn, owners and the forecast are all
git facts, and a ranking with none of them is a horoscope with a table around it.

Usage: `python scripts/upkeep.py [--json] [--since STR] [--top N] [--root PATH]`.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

ROOT = HERE.parent
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The window the brief names. `--since` takes any git approxidate.
DEFAULT_SINCE = "90 days ago"
#: "Who owns this" needs a habit, not a visit: three touches inside the window.
OWNER_TOUCHES = 3
#: Below three commits a slope has two free parameters and one datapoint; print `no trend`.
MIN_TREND_COMMITS = 3
#: And below a week the "rate" is a burst: 23 commits in one day says the lanes were busy, not that
#: the file grows 23 commits a day for a quarter. A truncated window prints `no trend`.
MIN_WINDOW_DAYS = 7.0
#: A quarter. A budget landing inside the next one is the actionable forecast.
QUARTER_WEEKS = 13.0
#: Within 30 % of budget *and* changing is the point where the next feature is expensive.
AT_RISK_FILL = 0.7
AT_RISK_CHURN = 3
#: The last warning `check_sizes` gives on its own: split before the next edit is a style fight.
SPLIT_NOW_FILL = 0.9
#: How many orphans get a `git log -1` each; the rest are named as a count, not silently cut.
ORPHAN_DETAIL = 25
#: How many ranked rows the page prints. The JSON carries all of them.
TOP = 10

FORMULA = (
    "risk = clip( churn/10 x (lines/ceiling) x (1 + fan_in/10) "
    "x (1 if contact in {none, unknown} else 0.5), 0, 1 )"
)
NOT_MEASURED_GRAPH = "fan-in: NOT MEASURED (graph not on this base)"
CONTACT_UNKNOWN = "unknown (no lake run recorded a blob)"


class NoHistory(SystemExit):
    """No git history: the tool must say why and stop, never rank on empty inputs."""


def _run(root: Path, *args: str) -> str:
    try:
        done = proc.run(["git", *args], cwd=root, timeout=120)  # git is on PATH
    except OSError as exc:  # no git binary at all
        raise NoHistory(
            f"upkeep: git unavailable ({exc}): churn and owners are unmeasurable"
        ) from exc
    if done.timed_out:  # a hung repository, ended at our own budget
        raise NoHistory(
            "upkeep: git unavailable (timed out after 120s): churn and owners are unmeasurable"
        )
    if not done.ok:
        raise NoHistory(f"upkeep: git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


def history_age(root: Path) -> int:
    """Commits reachable from HEAD, or `NoHistory`. The gate before every other git call."""
    try:
        count = int(_run(root, "rev-list", "--count", "HEAD").strip() or 0)
    except (NoHistory, ValueError) as exc:
        raise NoHistory(
            "upkeep: no git history in this tree: churn, owners and the forecast are git facts, "
            "so there is nothing to rank (refusing rather than printing zeros)"
        ) from exc
    if count < 1:
        raise NoHistory(
            "upkeep: no git history in this tree: churn, owners and the forecast are git facts, "
            "so there is nothing to rank (refusing rather than printing zeros)"
        )
    return count


def parse_numstat(text: str) -> dict[str, dict[str, Any]]:
    """One `git log --numstat` transcript into per-path commits, authors, times and line deltas.

    A rename line (`old => new`, or the brace form for a shared prefix) names two paths in one
    field, and guessing which one moved would attribute a stranger's commits to this file, so
    those lines are counted and skipped (the caller prints the count when it is not zero).
    """
    rows: dict[str, dict[str, Any]] = {}
    commits = 0
    times: list[int] = []
    for block in text.split("\x00"):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        head = lines[0].split("|")
        if len(head) != 3:
            continue
        commits += 1
        _sha, at, author = head
        try:
            stamp = int(at)
        except ValueError:
            continue
        times.append(stamp)
        for line in lines[1:]:
            fields = line.split("\t")
            if len(fields) != 3 or "=>" in fields[2] or "{" in fields[2]:
                continue
            path = fields[2]
            row = rows.setdefault(
                path, {"commits": 0, "authors": Counter(), "added": 0, "deleted": 0}
            )
            row["commits"] += 1
            row["authors"][author] += 1
            if fields[0] != "-":
                row["added"] += int(fields[0])
                row["deleted"] += int(fields[1])
    window = (max(times) - min(times)) / 86400.0 if len(times) > 1 else 0.0
    result: dict[str, Any] = {"paths": rows, "commits": commits, "window_days": window}
    return result


def churn(root: Path, since: str) -> dict[str, Any]:
    text = _run(root, "log", f"--since={since}", "--numstat", "--pretty=format:%x00%h|%at|%an")
    return parse_numstat(text)


def fan_in(root: Path) -> tuple[dict[str, int] | None, str]:
    """Importers per path from the existing concept index, or `None` and the reason why."""
    try:
        sys.path.insert(0, str(HERE))
        import concepts  # pyrefly: ignore[missing-import]

        surveyed = concepts.survey()
    except Exception as exc:  # a missing graph is a finding, not a crash
        return None, f"NOT MEASURED (concept index unavailable: {type(exc).__name__})"
    counts = {path: len(who) for path, who in surveyed.imported_by.items()}
    try:
        universe = dict.fromkeys(concepts.tracked_files(), 0)
    except Exception as exc:  # a graph with no file list cannot tell "0 importers" from "not read"
        return None, f"NOT MEASURED (concept index has no file list: {type(exc).__name__})"
    universe.update(counts)
    return universe, (
        f"scripts/concepts.py tracked-text import graph ({len(universe)} tracked texts, "
        f"{len(counts)} with importers); the impact-gate graph is not on this base"
    )


def _last_touches(root: Path, paths: list[str]) -> dict[str, tuple[str, str]]:
    """(date, author) of the newest commit touching each path, in **one** git call.

    `git log -1 -- <path>` per candidate is correct and was 0.02 s a call on an idle box, but a
    lane shares its CPU with a dozen others: 25 children at load 15 cost more than the whole
    ranking. Newest-first means the first time a path appears here is its last touch.
    """
    if not paths:
        return {}
    out = _run(
        root, "log", "--name-only", "--pretty=format:%x00%ad|%an", "--date=short", "--", *paths
    )
    want = set(paths)
    found: dict[str, tuple[str, str]] = {}
    for block in out.split("\x00"):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        when, _, who = lines[0].partition("|")
        for path in lines[1:]:
            if path in want and path not in found:
                found[path] = (when, who or "unknown")
    return found


def current_blobs(root: Path) -> dict[str, str]:
    out = _run(root, "ls-tree", "-r", "HEAD", "--format=%(objectname) %(path)")
    found: dict[str, str] = {}
    for line in out.splitlines():
        sha, _, path = line.partition(" ")
        if path:
            found[path] = sha
    return found


def lake_contact(root: Path, paths: list[str]) -> tuple[dict[str, tuple[str, int]], dict[str, Any]]:
    """(status, tests) per path from the lake's `test_coverage` x `run_blobs`, and its source."""
    info: dict[str, Any] = {"lake": None, "blob_rows": 0, "coverage_runs": 0, "status": "unknown"}
    try:
        sys.path.insert(0, str(HERE.parent / "harness" / "bin"))
        from tools.test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception as exc:  # no duckdb, no lake: unknown, with the reason on the page
        info["status"] = f"unknown (lake unavailable: {type(exc).__name__})"
        return dict.fromkeys(paths, ("unknown", 0)), info
    blob_rows = conn.execute("SELECT count(*) FROM run_blobs").fetchone()[0]
    info["blob_rows"] = int(blob_rows)
    info["coverage_runs"] = int(
        conn.execute("SELECT count(*) FROM coverage_runs WHERE ok").fetchone()[0]
    )
    try:
        info["lake"] = str(lake.lake_path())
    except Exception:
        info["lake"] = None
    if not blob_rows:
        info["status"] = CONTACT_UNKNOWN
        return dict.fromkeys(paths, ("unknown", 0)), info
    recorded = {
        (run, path): blob
        for run, path, blob in conn.execute("SELECT run_id, path, blob FROM run_blobs").fetchall()
    }
    covered: dict[str, list[tuple[str, str]]] = {}
    for source, nodeid, run in conn.execute(
        "SELECT source_file, nodeid, run_id FROM test_coverage"
    ).fetchall():
        covered.setdefault(source, []).append((nodeid, run))
    want = set(paths)
    now = current_blobs(root)
    found: dict[str, tuple[str, int]] = {}
    for path in paths:
        hits = covered.get(path, [])
        if not hits:
            found[path] = ("none", 0)
            continue
        fresh = {nodeid for nodeid, run in hits if recorded.get((run, path)) == now.get(path)}
        stale = any((run, path) in recorded for _nodeid, run in hits)
        if fresh:
            found[path] = ("fresh", len(fresh))
        elif stale:
            found[path] = ("stale", 0)
        else:
            found[path] = ("unknown", 0)
    info["status"] = "measured"
    return {path: found.get(path, ("none", 0)) for path in want}, info


def forecast(
    row: dict[str, Any],
) -> dict[str, Any]:
    """`budget in ~N weeks`, or the reason there is no honest slope to print."""
    lines, ceiling = row["lines"], row["ceiling"]
    churn_row = row["churn_row"] or {}
    commits, window_days = churn_row.get("commits", 0), row["window_days"]
    if lines >= ceiling:
        return {"kind": "over ceiling", "weeks": 0.0, "commits": commits}
    if row["fill"] >= SPLIT_NOW_FILL:
        return {"kind": "split now", "weeks": None, "commits": commits}
    if commits < MIN_TREND_COMMITS:
        return {
            "kind": "no trend",
            "weeks": None,
            "commits": commits,
            "why": f"{commits} commit(s) in the window, need {MIN_TREND_COMMITS}",
        }
    if window_days < MIN_WINDOW_DAYS:
        return {
            "kind": "no trend",
            "weeks": None,
            "commits": commits,
            "why": (
                f"window {window_days:.1f} d < {MIN_WINDOW_DAYS:.0f} d: a burst is not a rate "
                f"({commits} commits would extrapolate to a quarter)"
            ),
        }
    net = (churn_row.get("added", 0) - churn_row.get("deleted", 0)) / commits
    if net <= 0:
        return {
            "kind": "no trend",
            "weeks": None,
            "commits": commits,
            "why": f"net {net:.0f} lines/commit: shrinking, not filling",
        }
    if window_days <= 0:
        return {"kind": "no trend", "weeks": None, "commits": commits, "why": "window too short"}
    per_week = net * (commits / (window_days / 7.0))
    weeks = (ceiling - lines) / per_week if per_week > 0 else None
    return {
        "kind": "budget",
        "weeks": weeks,
        "commits": commits,
        "net_per_commit": round(net, 2),
        "lines_per_week": round(per_week, 2),
    }


def score(churn_row: dict[str, Any] | None, fill: float, fan: int | None, contact: str) -> float:
    """The printed formula, in the printed order, before the clip. `fan` None adds `(1 + 0/10)`.

    The page sorts by this unclipped product and prints the clipped one: a dozen modules saturate
    at 1.0, and ordering them by the clipped value would be ordering a tie by churn alone.
    """
    churn_part = (churn_row or {}).get("commits", 0) / 10.0
    fan_part = 1 + (fan or 0) / 10.0
    contact_part = 0.5 if contact == "fresh" else 1.0
    return churn_part * fill * fan_part * contact_part


def clip(raw: float) -> float:
    return round(min(1.0, max(0.0, raw)), 4)


def build(root: Path = ROOT, since: str = DEFAULT_SINCE) -> dict[str, Any]:
    total_commits = history_age(root)
    churned = churn(root, since)
    imports, graph_why = fan_in(root)
    budgets = {}
    budget_file = root / "scripts" / "size_budgets.json"
    if budget_file.exists():
        budgets = json.loads(budget_file.read_text())
    files = [
        (rel, size, ceiling)
        for rel, size, ceiling in check_sizes.tracked_files(root)
        if size >= check_sizes.SMALL_FILE_LINES
    ]
    paths = [rel for rel, _size, _ceiling in files]
    contact, contact_info = lake_contact(root, paths)
    rows: list[dict[str, Any]] = []
    for rel, size, ceiling in files:
        # The recorded budget is the ratchet ("this file may not grow"); the ceiling is the design
        # prompt it was recorded against, and the only denominator a forecast can count down to.
        ratchet = budgets.get(rel)
        if ratchet is not None and ratchet < check_sizes.SMALL_FILE_LINES:
            ratchet = None
        churn_row = churned["paths"].get(rel)
        owners = sorted(
            (
                (name, n)
                for name, n in (churn_row or {}).get("authors", {}).items()
                if n >= OWNER_TOUCHES
            ),
            key=lambda pair: (-pair[1], pair[0]),
        )
        status, tests = contact.get(rel, ("none", 0))
        fan = imports.get(rel) if imports is not None else None
        row = {
            "path": rel,
            "lines": size,
            "ceiling": ceiling,
            "ratchet": ratchet,
            "fill": round(size / ceiling, 4),
            "churn": 0 if churn_row is None else churn_row["commits"],
            "churn_row": churn_row,
            "window_days": churned["window_days"],
            "owners": [{"name": name, "touches": n} for name, n in owners],
            "fan_in": fan,
            "contact": status,
            "tests": tests,
        }
        row["forecast"] = forecast(row)
        row["raw"] = round(score(churn_row, row["fill"], fan, status), 4)
        row["risk"] = clip(row["raw"])
        rows.append(row)
    rows.sort(key=lambda row: (-row["raw"], -row["churn"], row["path"]))
    orphans, candidates, pending = [], [], []
    for row in rows:
        # "No reader" (fan-in 0) has to be measured, so a .svelte module with no importer edge is
        # never a candidate; "no owner" is measured by the window. Contact splits a proven orphan
        # from a proposal the lake cannot yet judge, and the page says which is which.
        if not row["owners"] and row["fan_in"] == 0:
            pending.append(row)
    touched = _last_touches(root, [row["path"] for row in pending])
    for row in pending:
        when, who = touched.get(row["path"], ("never", "unknown"))
        found = {
            "path": row["path"],
            "last_touch": when,
            "author": who,
            "lines": row["lines"],
            "churn": row["churn"],
            "contact": row["contact"],
            "fill": row["fill"],
        }
        if row["contact"] == "none":
            orphans.append(found)
        else:
            candidates.append(found)
    orphans, candidates = orphans[:ORPHAN_DETAIL], candidates[:ORPHAN_DETAIL]
    breached = [row for row in rows if (row["forecast"].get("weeks") or 1e9) <= QUARTER_WEEKS]
    at_risk = [
        row
        for row in rows
        if (row["fill"] >= AT_RISK_FILL and row["churn"] >= AT_RISK_CHURN) or row in breached
    ]
    return {
        "tool": "upkeep",
        "version": 1,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "since": since,
        "window_days": round(churned["window_days"], 2),
        "commits_in_window": churned["commits"],
        "commits_in_history": total_commits,
        "formula": FORMULA,
        "fan_in": {"measured": imports is not None, "source": graph_why},
        "contact": contact_info,
        "rules": {
            "at_risk": f"fill >= {AT_RISK_FILL} and churn >= {AT_RISK_CHURN}, or a forecast "
            f"<= {QUARTER_WEEKS:.0f} weeks",
            "orphan": "no owner (>= 3 touches/90 d) AND contact none AND fan-in 0 (all measured)",
            "owner_touches": OWNER_TOUCHES,
            "min_trend_commits": MIN_TREND_COMMITS,
            "min_window_days": MIN_WINDOW_DAYS,
        },
        "counts": {
            "measured": len(rows),
            "at_risk": len(at_risk),
            "orphans": len(orphans),
            "audit_candidates": len(candidates),
            "forecasts_breached": len(breached),
            "contact_unknown": sum(1 for row in rows if row["contact"] == "unknown"),
            "no_owner": sum(1 for row in rows if not row["owners"]),
        },
        "rows": rows,
        "orphans": orphans,
        "audit_candidates": candidates,
    }


def _forecast_text(one: dict[str, Any]) -> str:
    kind, weeks = one.get("kind"), one.get("weeks")
    if kind == "budget" and weeks is not None:
        return (
            f"budget in ~{weeks / 4.3:.0f} months"
            if weeks >= 8
            else f"budget in ~{weeks:.0f} weeks"
        )
    return str(kind)


def _contact_text(row: dict[str, Any]) -> str:
    status, tests = row["contact"], row["tests"]
    if status == "fresh":
        return f"{tests} test{'s' if tests != 1 else ''}"
    return status


def render(page: dict[str, Any], top: int = TOP) -> str:
    counts = page["counts"]
    out = [
        f"upkeep: {counts['measured']} modules measured · {counts['at_risk']} at risk · "
        f"{counts['orphans']} orphan(s) · {counts['audit_candidates']} audit candidate(s) · "
        f"{counts['forecasts_breached']} forecast(s) <= {QUARTER_WEEKS:.0f} weeks · "
        f"{page['commits_in_window']} commits / {page['window_days']:.0f} d window",
        f"formula  {FORMULA}",
        "inputs   churn = `git log --since=" + page["since"] + "` commits · fill = check_sizes "
        "lines/ceiling (the recorded budget is a ratchet at today's size, so it counts down to "
        "the ceiling) · fan-in = importers in " + page["fan_in"]["source"] + " · owners = >="
        f"{OWNER_TOUCHES} touches in the window · contact = lake test_coverage x run_blobs",
        f"lake     {page['contact']['status']} · {page['contact']['blob_rows']} blob row(s) · "
        f"{page['contact']['coverage_runs']} ok coverage run(s)",
        "cannot see  fan-in for a path with no importer edge (.svelte, .ts, Makefile) · contact "
        "for a module no blob-recording run executed · duplication (a separate seam)",
        f"  {'risk':>5}  {'path':<44} {'lines/ceiling':>13}  {'churn':>5}  {'fan-in':>6}  "
        f"{'contact':<12}  forecast",
    ]
    for row in page["rows"][:top]:
        contact = _contact_text(row)
        fan = "NOT M" if row["fan_in"] is None else str(row["fan_in"])
        room = f"{row['lines']}/{row['ceiling']}"
        if row.get("ratchet") == row["lines"]:
            room += "*"
        out.append(
            f"  {row['risk']:>5.2f}  {row['path']:<44} {room:>13}  {row['churn']:>5}  "
            f"{fan:>6}  {contact:<12}  {_forecast_text(row['forecast'])}"
        )
    out.append("* ratchet at today's size: this file may not grow even though the ceiling has room")
    out.append(
        "          ordered by the unclipped product: a row that saturates prints 1.00 and its "
        "arithmetic is in the decomposition below"
    )
    out.append("")
    out.append("decomposition (top 3 — every input named, multiply left to right)")
    for rank, row in enumerate(page["rows"][:3], start=1):
        churn_part = row["churn"] / 10.0
        fan_part = 1 + (row["fan_in"] or 0) / 10.0
        contact_part = 0.5 if row["contact"] == "fresh" else 1.0
        fan_note = " (fan-in unmeasured -> 0)" if row["fan_in"] is None else ""
        product = churn_part * row["fill"] * fan_part * contact_part
        out.append(
            f"  {rank}. {row['path']}  churn {row['churn']}/10 = {churn_part:.3f}"
            f" x fill {row['lines']}/{row['ceiling']} = {row['fill']:.3f}"
            f" x (1 + {row['fan_in'] or 0}/10) = {fan_part:.2f}{fan_note}"
            f" x contact {contact_part:.2f} ({row['contact']})"
            f" = {product:.4f} -> {row['risk']:.2f}"
        )
    out.append("")
    out.append(
        f"ORPHANS (proposals, never deletions — the audit decides): {counts['orphans']} with no "
        "owner, contact none and fan-in 0, all three measured"
    )
    out.extend(_orphan_lines(page["orphans"]))
    out.append(
        f"AUDIT FIRST: {counts['audit_candidates']} with no owner in {page['window_days']:.0f} d "
        "and no importer — contact is unknown, so they are a question for the audit, not a "
        "verdict; listed until the lake records blobs for a run"
    )
    out.extend(_orphan_lines(page["audit_candidates"]))
    if counts["contact_unknown"]:
        out.append(
            f"NOTE     contact unknown for {counts['contact_unknown']} module(s): the lake's "
            "run_blobs has no row for them, so the page says unknown and not 'untested' "
            "(the contact factor is 1.0 for all of them, which changes no order)"
        )
    return "\n".join(out)


def _orphan_lines(found: list[dict[str, Any]]) -> list[str]:
    return [
        f"  {one['path']:<52} {one['lines']:>4} lines  churn {one['churn']:>2}  "
        f"last touch {one['last_touch']} ({one['author']})"
        for one in found
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maintainability ranking with a forecast.")
    parser.add_argument("--json", action="store_true", help="one JSON document, same inputs")
    parser.add_argument("--since", default=DEFAULT_SINCE, help="git approxidate (default: 90 days)")
    parser.add_argument("--top", type=int, default=TOP, help=f"rows printed (default {TOP})")
    parser.add_argument("--root", default=str(ROOT), help="tree to measure (default: this repo)")
    args = parser.parse_args(argv)
    try:
        page = build(Path(args.root).resolve(), args.since)
    except NoHistory as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(page, indent=2, sort_keys=True))
    else:
        print(render(page, args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
