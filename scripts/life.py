"""`make life`: the lane's life as four events, and the two numbers that say if the harness works.

`reds` answers *what is broken* and `worklogs` answers *why*; neither can answer **how long work
takes** or **whether what landed stayed green**. Those need a lifecycle, so this file derives
exactly four event types from records that already exist, appends them to one file, and renders
one page over that file:

    lane.claimed   {lane, ts, sha, paths, cwd}        <- the claim ledger (scripts/lanes.py)
    lane.green     {lane, ts, sha, base}              <- the first scoped-gate run on its branch
    landing.merged {lane, ts, merge_sha, branch, commits}  <- `git log --merges`
    test.regressed {lane|null, ts, node, sha, introduced_by} <- the lake's green->red flip

**A missing end is `NOT MEASURED`, never 0.** A lane with no `lane.green` has an unknown lead
time; printing `0.0 h` would claim it landed the instant it claimed, and every later aggregate
would inherit that lie. The exclusion count travels with the number, in the same line, because a
p50 over 2 of 8 lanes and a p50 over 8 are different facts.

**What `backfilled` means here, and why the page quarantines it.** A row is `backfilled: true`
when the deriver had to *infer* the fact from a proxy instead of reading a record written when it
happened -- the claims register's rule, applied to events. Primary evidence is the ledger row, the
lake's run row, and a merge that carries the `land(lane/x)` convention this repository's lander
writes. A merge whose lane is inferred from a branch name (`Merge branch 'lane/x'`, a PR URL) is a
guess about which lane that branch was *this* week; a `lane.claimed` reconstructed from a branch's
first commit is a guess about when work started. Those rows are kept (history is not rewritten),
labelled, and **excluded from every total on the page**, with the count printed. They are the
difference between a number and an estimate that looks like a number.

**What it cannot see.** (1) The claim ledger is pruned at TTL and keeps only a lane's *current*
claim, so a lane that landed an hour ago can have no `lane.claimed` left; that is the gap the
partial-lifecycle line reports, not a reason to invent a start time. (2) The lake holds gate runs,
not landings: a landing with no later run of a reachable sha that contains it is `unknown`, not
green, so the change-failure denominator counts *covered* landings only -- and says how many were
covered by a run at the landing itself (`covered_by_gate`) and how many by ancestry alone
(`covered_by_lake`). A run whose sha no ref reaches covers nothing: `git gc` deletes the object, so
the coverage would evaporate and leave a remembered number behind. (3) A red whose node was never
observed green is a first red, not a regression, and is excluded by name. (4) A merge with no
recognisable lane (`Merge pull request #5 from x/y`, no branch) is counted `unattributed` and
never assigned to a lane by path overlap.

Usage:

    make life                 # derive, append what is new, print the page and its cut
    make life ARGS=--json     # the same facts as one object, for a trend line
    make life ARGS=--no-append   # render what the file already holds, write nothing
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT))

# Re-exported, not used here: the dedupe key and its ordering are part of the row contract a
# reader of this file needs, and a test writes a row the way the log holds it.
from life_sources import (  # noqa: E402,F401  # pyrefly: ignore[missing-import] - a sibling
    TYPES,
    LifeError,
    append,
    as_utc,
    cover,
    cut,
    events_path,
    identity,
    iso,
    landings,
    ordered,
    read_claims,
    read_events,
    read_flips,
    read_merges,
    read_runs,
    wip,
)

#: Bumped only by a breaking change; every reader also tolerates a row without it.
SCHEMA = 1

WINDOW_DAYS = 30
#: p95 is not extrapolated from a handful of rows (the capacity page's rule, same arithmetic).
P95_MIN_N = 5
TOP_REGRESSIONS = 3
TOP_WIP = 5

#: A row's required fields, by type. `lane` is null-able on `test.regressed` (the brief's shape):
#: a red can be real with no lane known, and `missing[]` names what is absent besides it.
REQUIRED: dict[str, tuple[str, ...]] = {
    "lane.claimed": ("lane", "ts", "sha"),
    "lane.green": ("lane", "ts", "sha"),
    "landing.merged": ("lane", "ts", "merge_sha", "branch"),
    "test.regressed": ("ts", "node", "sha", "introduced_by"),
}

CONVENTION = re.compile(r"^land\(lane/(?P<lane>[^)]+)\)")
BRANCH_MERGE = re.compile(r"^Merge branch 'lane/(?P<lane>[^']+)'")
PR_MERGE = re.compile(r"^Merge pull request #\d+ from [^/\s]+/lane/(?P<lane>[^\s]+)")
COMMIT_COUNT = re.compile(r"(\d+)\s+commits?\b")


# --- rows --------------------------------------------------------------------


def row(kind: str, ts: datetime | None, **fields: Any) -> dict[str, Any]:
    """One event: the type's required fields are always present, absent ones are null + named."""
    if kind not in TYPES:
        raise LifeError(f"{kind!r} is not one of the four event types: {' '.join(TYPES)}")
    made: dict[str, Any] = {"schema": SCHEMA, "type": kind, "ts": iso(ts)}
    made.update(fields)
    made.setdefault("lane", None)
    made.setdefault("evidence", "primary")
    made["backfilled"] = bool(made.get("backfilled", made["evidence"] != "primary"))
    made["missing"] = sorted(k for k in REQUIRED[kind] if made.get(k) in (None, "", []))
    return made


# --- the four derivations (pure: sources in, rows out) ------------------------


def claim_rows(claims: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """`lane.claimed` from the ledger. The ledger row IS the record written at claim time."""
    made = []
    for claim in claims:
        made.append(
            row(
                "lane.claimed",
                as_utc(claim.get("started"), naive="local"),
                lane=claim.get("lane"),
                paths=list(claim.get("paths") or []),
                sha=claim.get("sha") or None,
                branch=claim.get("branch") or None,
                cwd=claim.get("cwd") or None,
                evidence="primary",
            )
        )
    return made


def merge_rows(merges: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """`landing.merged` from `git log --merges`, lane by the `land(lane/x)` convention.

    A merge whose lane comes from a branch name instead is labelled `backfilled` and quarantined:
    branch names are reused between lanes, and the convention exists so that is not a guess.
    """
    made = []
    for merge in merges:
        subject = str(merge.get("subject") or "")
        lane, evidence = _lane_of(subject)
        if lane is None:
            continue  # counted by the caller as `unattributed`, never assigned by path overlap
        count = COMMIT_COUNT.search(subject)
        made.append(
            row(
                "landing.merged",
                as_utc(merge.get("ts")),
                lane=lane,
                merge_sha=merge.get("merge_sha"),
                branch=f"lane/{lane}",
                commits=int(count.group(1)) if (count and evidence == "primary") else None,
                subject=subject[:160],
                evidence=evidence,
            )
        )
    return made


def _lane_of(subject: str) -> tuple[str | None, str]:
    """(lane, evidence) from a merge subject: the convention is primary, a branch is inferred."""
    for pattern, evidence in (
        (CONVENTION, "primary"),
        (BRANCH_MERGE, "inferred"),
        (PR_MERGE, "inferred"),
    ):
        found = pattern.search(subject)
        if found:
            return found.group("lane").strip(), evidence
    return None, "inferred"


def green_rows(
    claims: Sequence[dict[str, Any]], runs: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """`lane.green`: the FIRST scoped-gate run that passed on the lane's own branch.

    Branch, not cwd: a worktree's path says nothing after it is deleted, and the claim already
    recorded the branch it was made on. A run with no git snapshot has no branch and cannot be
    attributed -- it is left out rather than credited to the lane that happened to be open.
    """
    first: dict[str, dict[str, Any]] = {}
    by_branch = {run.get("branch"): run for run in runs if run.get("green")}
    # Two lanes that claimed on one branch cannot both own the same passing run: the run happened
    # on a tree that held whichever of their work it held. The attribution is then a guess about
    # whose work was in it, so it is `inferred` and quarantined -- a false green shortens a lead
    # time, which is worse than an honest gap.
    lanes_per_branch: dict[str, int] = {}
    for claim in claims:
        if claim.get("lane") and claim.get("branch"):
            lanes_per_branch[claim["branch"]] = lanes_per_branch.get(claim["branch"], 0) + 1
    for claim in claims:
        lane, branch = claim.get("lane"), claim.get("branch")
        run = by_branch.get(branch)
        if not lane or run is None:
            continue
        shared = lanes_per_branch.get(str(branch), 0) > 1
        started = as_utc(run.get("started_at"))
        if lane in first and (first[lane].get("ts") or "") <= iso(started):
            continue
        first[lane] = row(
            "lane.green",
            started,
            lane=lane,
            sha=run.get("sha"),
            base=run.get("base"),
            run=run.get("run_id"),
            stage=run.get("stage"),
            evidence="inferred" if shared else "primary",
        )
    return list(first.values())


def regress_rows(
    flips: Sequence[dict[str, Any]], merges: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """`test.regressed`: a node the lake saw pass, then fail, at a sha later than a landing.

    `introduced_by` is the landing in the window between the green run and the red one, and it is
    null with `missing[]` when there is none or more than one -- a coin flip between two merges is
    not an attribution.
    """
    made = []
    for flip in flips:
        at = as_utc(flip.get("ts"))
        between = [
            merge
            for merge in merges
            if (merge.get("ts") or 0) <= (at.timestamp() if at else 0)
            and (merge.get("ts") or 0) > float(flip.get("prev_ts") or 0)
        ]
        branch = str(flip.get("branch") or "")
        made.append(
            row(
                "test.regressed",
                at,
                lane=branch[len("lane/") :] if branch.startswith("lane/") else None,
                node=flip.get("node"),
                sha=flip.get("sha"),
                introduced_by=between[-1]["merge_sha"] if len(between) == 1 else None,
                prev_run=flip.get("prev_run"),
                run=flip.get("run"),
                evidence="primary",
            )
        )
    return made


def derive(root: Path = ROOT) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """All four event types from the four existing sources, plus the counts the page needs."""
    claims = read_claims(root)
    merges = read_merges(root)
    runs = read_runs(root)
    flips, firsts = read_flips(root)
    rows = [
        *claim_rows(claims),
        *merge_rows(merges),
        *green_rows(claims, runs),
        *regress_rows(flips, merges),
    ]
    context = {
        "claims": len(claims),
        "merges": len(merges),
        "runs": len(runs),
        "flips": len(flips),
        "first_reds": len(firsts),
        "unattributed_merges": sum(
            1 for m in merges if _lane_of(str(m.get("subject") or ""))[0] is None
        ),
        "covered": landings(
            [m for m in merges if _lane_of(str(m.get("subject") or ""))[0] is not None], root
        ),
        "wip": wip(root),
        "classes": {str(c.get("lane")): lane_class(c.get("paths") or []) for c in claims},
    }
    return rows, context


# --- the page ----------------------------------------------------------------


def percentile(values: Sequence[float], fraction: float) -> float | None:
    """The nearest-rank percentile; None on an empty list, because an empty list has no p95."""
    if not values:
        return None
    ordered_values = sorted(values)
    rank = max(1, min(len(ordered_values), round(fraction * len(ordered_values) + 0.5)))
    return ordered_values[rank - 1]


def _hours(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:.2f} h" if value < 48 else f"{value / 24:.1f} d"


def _lanes(events: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """One record per lane: which of the three lifecycle events it has, and the first of each."""
    lanes: dict[str, dict[str, Any]] = {}
    for item in events:
        name = item.get("lane")
        if not name:
            continue
        slot = lanes.setdefault(name, {"claimed": None, "green": None, "merged": None})
        kind = item["type"]
        key = {"lane.claimed": "claimed", "lane.green": "green", "landing.merged": "merged"}.get(
            kind
        )
        if key and slot[key] is None:
            slot[key] = item
    return lanes


def lane_class(paths: Sequence[str]) -> str:
    """What kind of work a claim is: docs, tests, or code. From the paths it named, nothing else.

    It exists because a docs lane and a code lane are different work, and one p50 over both hides
    the only comparison a manager can act on. It is a claim's shape, not a judgement of value:
    a lane that claims a `.md` and a `.py` is `code`, because the code is what can break.
    """
    files = [str(p) for p in paths]
    if not files:
        return "unknown"
    if all(path.endswith(".md") for path in files):
        return "docs"
    if all(
        "/tests/" in path
        or "/test_" in path
        or path.startswith("test_")
        or ".spec." in path
        or ".test." in path
        or path.endswith(".svelte.ts")
        for path in files
        if not path.endswith(".md")
    ):
        return "test"
    return "code"


def lead_time(
    events: Sequence[dict[str, Any]],
    window: tuple[datetime, datetime],
    classes: dict[str, str] | None = None,
) -> dict[str, Any]:
    """`merged - claimed` per lane and per lane class, with the exclusions that make it readable."""
    lanes = _lanes(events)
    since, until = window
    hours: list[float] = []
    per_class: dict[str, list[float]] = {}
    reasons = {"no claim": 0, "no green": 0, "backfilled": 0, "outside 30 d": 0}
    for name, slot in lanes.items():
        merged = slot["merged"]
        if merged is None:
            continue
        at = as_utc(merged.get("ts"))
        if at is None or not since <= at <= until:
            reasons["outside 30 d"] += 1
            continue
        claimed = slot["claimed"]
        if claimed is None:
            reasons["no claim"] += 1
            continue
        if claimed.get("backfilled") or merged.get("backfilled"):
            reasons["backfilled"] += 1
            continue
        start = as_utc(claimed.get("ts"))
        if start is None:
            reasons["no claim"] += 1
            continue
        if slot["green"] is None:
            reasons["no green"] += 1
            continue
        measured = (at - start).total_seconds() / 3600
        hours.append(measured)
        per_class.setdefault((classes or {}).get(name, "unknown"), []).append(measured)
    return {
        "n": len(hours),
        "p50": percentile(hours, 0.50),
        "p95": percentile(hours, 0.95),
        "excluded": reasons,
        "classes": per_class,
    }


def change_failure(
    events: Sequence[dict[str, Any]], context: dict[str, Any], window: tuple[datetime, datetime]
) -> dict[str, Any]:
    """Regressions over *covered* landings: a landing nobody ran afterwards is unknown, not green.

    The denominator counts only landings this log holds a primary row for (a `land(lane/x)`
    merge). Every other merge in the window is either unattributed or quarantined, and neither may
    enter a rate: 0 regressions over merges nobody attributed would print `0%`, which is the one
    number this page may never invent.

    The numerator is split by *how* the coverage was established, because the two rules are not
    equally strong: `covered_by_gate` is a gate run recorded at the merge sha, `covered_by_lake` is
    ancestry alone. `vanished` counts landings whose only covering runs named a sha no ref
    reaches -- coverage `git gc` will delete, reported as `unknown` and named as such.
    """
    since, until = window
    graded = {str(m.get("merge_sha")): m for m in context.get("covered") or []}
    attributed = [
        e
        for e in events
        if e["type"] == "landing.merged" and not e.get("backfilled") and _inside(e, since, until)
    ]
    regressions = [
        e
        for e in events
        if e["type"] == "test.regressed" and not e.get("backfilled") and _inside(e, since, until)
    ]

    def rule(merge_sha: Any) -> str | None:
        graded_merge = graded.get(str(merge_sha)) or {}
        return graded_merge.get("covered_by") if graded_merge.get("covered") else None

    by_gate = sum(1 for e in attributed if rule(e.get("merge_sha")) == "gate")
    by_lake = sum(1 for e in attributed if rule(e.get("merge_sha")) == "lake")
    return {
        "landings": len(attributed),
        "landings_covered": by_gate + by_lake,
        "covered_by_gate": by_gate,
        "covered_by_lake": by_lake,
        "unknown": len(attributed) - by_gate - by_lake,
        "vanished": sum(
            1 for e in attributed if (graded.get(str(e.get("merge_sha"))) or {}).get("vanished")
        ),
        # Covered does not mean green: a covering run can have been red, and a denominator made of
        # red runs reads like a healthy tree once the numerator is 0. Counted, so it cannot.
        "covered_red": sum(
            1
            for e in attributed
            if (graded.get(str(e.get("merge_sha"))) or {}).get("covered")
            and not (graded.get(str(e.get("merge_sha"))) or {}).get("covered_green", True)
        ),
        "regressions": len(regressions),
        "top": regressions[:TOP_REGRESSIONS],
        "first_reds": context.get("first_reds", 0),
        "unattributed": context.get("unattributed_merges", 0),
        "quarantined_merges": sum(
            1 for e in events if e["type"] == "landing.merged" and e.get("backfilled")
        ),
    }


def _inside(item: dict[str, Any], since: datetime, until: datetime) -> bool:
    at = as_utc(item.get("ts"))
    return at is not None and since <= at <= until


def page(
    events: Sequence[dict[str, Any]], context: dict[str, Any], path: Path
) -> tuple[list[str], dict]:
    """The one page, and the same facts as data (`--json`)."""
    now = datetime.now(UTC)
    window = (now - timedelta(days=WINDOW_DAYS), now)
    counts = {kind: sum(1 for e in events if e["type"] == kind) for kind in TYPES}
    quarantined = sum(1 for e in events if e.get("backfilled"))
    stamps = sorted(e["ts"] for e in events if e.get("ts"))
    lead = lead_time(events, window, context.get("classes"))
    fail = change_failure(events, context, window)
    lanes = _lanes(events)
    partial = [
        name
        for name, slot in lanes.items()
        if None in (slot["claimed"], slot["green"], slot["merged"])
    ]
    missing = {
        "lane.green": sum(1 for s in lanes.values() if s["green"] is None),
        "landing.merged": sum(1 for s in lanes.values() if s["merged"] is None),
        "lane.claimed": sum(1 for s in lanes.values() if s["claimed"] is None),
    }
    here = cut(path)
    lines = [
        f"life: {len(events)} events · {path}",
        f"cut sha256 {here['sha256'] or 'none'} · {here['bytes']} B · schema {SCHEMA}",
        "types "
        + " · ".join(f"{kind} {counts[kind]}" for kind in TYPES)
        + f" · quarantined (backfilled) {quarantined}",
        f"observed {stamps[0] if stamps else 'nothing'} → {stamps[-1] if stamps else 'nothing'}"
        f" (this page: {WINDOW_DAYS} days)",
        "",
    ]
    # Lead time -----------------------------------------------------------------
    if lead["n"] == 0:
        why = " · ".join(f"{k} {v}" for k, v in lead["excluded"].items() if v) or "no landings"
        lines.append(f"Lead time (landing.merged - lane.claimed): NOT MEASURED (n 0 · {why})")
    else:
        p95 = _hours(lead["p95"]) if lead["n"] >= P95_MIN_N else "n<5, not reported"
        why = " · ".join(f"{k} {v}" for k, v in lead["excluded"].items() if v) or "none"
        lines.append(
            f"Lead time  n {lead['n']}  p50 {_hours(lead['p50'])}  p95 {p95}"
            f"  excluded: {sum(lead['excluded'].values())} ({why})"
        )
        for name, values in sorted(lead["classes"].items()):
            tail = (
                _hours(percentile(values, 0.95))
                if len(values) >= P95_MIN_N
                else "n<5, not reported"
            )
            lines.append(
                f"  {name:<8} n {len(values)}  p50 {_hours(percentile(values, 0.50))}  p95 {tail}"
            )
    lines.append("")
    # Change-failure -------------------------------------------------------------
    # The denominator is printed with the split and with what it could not cover: one number for
    # "somebody ran a gate on this landing", one for "a later run's history contains it", and the
    # count of landings nobody observed. A rate whose coverage rests on an object `git gc` deletes
    # is not a rate, so `vanished` is named on its own line rather than folded into `unknown`.
    split = (
        f"covered_by_gate {fail['covered_by_gate']} · covered_by_lake {fail['covered_by_lake']}"
        f" · unknown {fail['unknown']}"
    )
    if fail["covered_red"]:
        split += f" · observed red {fail['covered_red']}"
    if fail["landings_covered"] == 0:
        lines.append(
            "Change-failure: NOT MEASURED (0 of "
            f"{fail['landings']} attributed landings have a reachable gate run covering them"
            f" · {split}"
            f" · first reds excluded {fail['first_reds']}"
            f" · merges quarantined (backfilled) {fail['quarantined_merges']}"
            f" · merges unattributed {fail['unattributed']})"
        )
    else:
        rate = fail["regressions"] / fail["landings_covered"]
        lines.append(
            f"Change-failure  {fail['regressions']} regressions / "
            f"{fail['landings_covered']} covered landings = {rate:.0%}"
            f"  ({split} · {fail['landings']} landings in {WINDOW_DAYS} d,"
            f" first reds excluded {fail['first_reds']})"
        )
    if fail["vanished"]:
        lines.append(
            f"  {fail['vanished']} landing(s) had coverage only from a sha no ref reaches,"
            " so git gc deletes it: unknown, not green"
        )
    for item in fail["top"]:
        node = str(item.get("node") or "?")
        lines.append(
            f"  regression  {node[:64]}  sha {(item.get('sha') or '?')[:8]}"
            f"  introduced_by {(item.get('introduced_by') or 'NOT MEASURED')[:8]}"
        )
    if not fail["top"]:
        lines.append("  regressions: none observed in the lake")
    lines.append("")
    # WIP age --------------------------------------------------------------------
    open_branches = context.get("wip") or []
    oldest = open_branches[0]["age_days"] if open_branches else None
    lines.append(
        f"WIP age  {len(open_branches)} unlanded branch(es) · oldest "
        f"{f'{oldest:.1f} d' if oldest is not None else 'NOT MEASURED'}"
        f" (tip of no lane branch is in the integration ref)"
    )
    for branch in open_branches[:TOP_WIP]:
        ahead = "?" if branch["ahead"] is None else str(branch["ahead"])
        lines.append(f"  {branch['age_days']:5.1f} d  {branch['branch']}  {ahead} commit(s) ahead")
    lines.append("")
    # The honest gap -------------------------------------------------------------
    lines.append(
        f"Partial lifecycles  {len(partial)} of {len(lanes)} lane(s) have a missing end"
        f" (no lane.green {missing['lane.green']} · no landing.merged {missing['landing.merged']}"
        f" · no lane.claimed {missing['lane.claimed']})"
    )
    for name in partial[:TOP_WIP]:
        slot = lanes[name]
        got = " ".join(
            f"{k} {'yes' if v else 'NOT MEASURED'}"
            for k, v in (
                ("claimed", slot["claimed"]),
                ("green", slot["green"]),
                ("merged", slot["merged"]),
            )
        )
        gap = ",".join(
            k
            for k, v in (
                ("lane.claimed", slot["claimed"]),
                ("lane.green", slot["green"]),
                ("landing.merged", slot["merged"]),
            )
            if v is None
        )
        lines.append(f"  {name[:28]:28} {got}  missing: {gap}")
    lines.append("")
    lines.append(
        f"sources: claims {context['claims']} · merges {context['merges']}"
        f" (unattributed {context['unattributed_merges']}) · gate runs {context['runs']}"
        f" · green→red flips {context['flips']} · first reds {context['first_reds']}"
    )
    lines.append(
        "not measured by this tool: a landing with no later run is unknown, a claim the ledger"
        " pruned is gone, and a merge without a lane name is never assigned by path overlap"
    )
    facts = {
        "cut": here,
        "counts": counts,
        "quarantined": quarantined,
        "lead_time": {k: v for k, v in lead.items() if k != "values"},
        "change_failure": {k: v for k, v in fail.items() if k != "top"},
        "top_regressions": [item.get("node") for item in fail["top"]],
        "wip": {
            "count": len(open_branches),
            "oldest_days": oldest,
            "branches": open_branches[:TOP_WIP],
        },
        "partial": {"lanes": len(lanes), "missing": missing, "names": partial},
    }
    return lines, facts


# --- the command -------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    found = argparse.ArgumentParser(
        prog="life", description="Derive the four lifecycle events, then print the one page."
    )
    found.add_argument("--json", action="store_true", help="the same facts as one object")
    found.add_argument(
        "--no-append", action="store_true", help="render what is on disk, write nothing"
    )
    found.add_argument("--events", default=None, help="read this events.jsonl instead")
    found.add_argument("--root", default=None, help="the checkout to derive from")
    return found


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    root = Path(args.root).resolve() if args.root else ROOT
    path = Path(args.events).resolve() if args.events else events_path(root)
    # Derive every time, append only when allowed: `--no-append` renders the file's own numbers,
    # and the source counts on the page must not read 0 because this pass skipped the read.
    rows, context = derive(root)
    events = read_events(path)
    if not events:
        print(
            f"life: NOT MEASURED (no events at {path}: nothing has claimed, run or landed"
            " under this clone since the log existed)",
            file=sys.stderr,
        )
        return 2
    if not args.no_append:
        fresh = append(path, rows)
        if fresh:
            print(f"appended {len(fresh)} new event(s) to {path}", file=sys.stderr)
    lines, facts = page(events, context, path)
    if args.json:
        print(json.dumps(facts, indent=1, sort_keys=True, default=str))
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
