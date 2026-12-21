"""Presentation for `scripts/workflow_eval.py`: the one-page scoreboard, delta lines and drift diff.

Rendering is separated from derivation so the figures (workflow_eval.py) and the page a manager
reads can change without touching each other; neither holds a number the other derives.
`scoreboard` is a pure function of the snapshot and the previous snapshot, so `--check` re-renders
the committed page from the committed JSON and refuses byte drift.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def flatten(node: Any, prefix: str = "") -> dict[str, Any]:
    """Every numeric leaf of a metrics tree as `dotted.path -> value` (text rows excluded)."""
    flat: dict[str, Any] = {}
    if isinstance(node, dict):
        for key in sorted(node):
            if key in ("source", "definition", "why", "state") and not isinstance(node[key], dict):
                continue
            flat.update(flatten(node[key], f"{prefix}{key}."))
    elif isinstance(node, bool) or not isinstance(node, (int, float)):
        return {}
    else:
        flat[prefix.rstrip(".")] = node
    return flat


def fmt(value: Any) -> str:
    if isinstance(value, float):
        text = f"{round(value, 4):.4f}".rstrip("0").rstrip(".")
        return text or "0"
    return str(value)


def moves(previous: dict[str, Any], current: dict[str, Any]) -> list[dict[str, Any]]:
    before = flatten(previous.get("metrics", {}))
    after = flatten(current.get("metrics", {}))
    found: list[dict[str, Any]] = []
    for key in sorted(set(before) | set(after)):
        old, new = before.get(key), after.get(key)
        if old is None or new is None or round(float(old), 4) == round(float(new), 4):
            continue
        found.append(
            {
                "metric": key,
                "before": old,
                "after": new,
                "change": round(float(new) - float(old), 4),
            }
        )
    found.sort(key=lambda row: (-abs(row["change"]), row["metric"]))
    return found


def top_risks(snapshot: dict[str, Any], limit: int = 3) -> list[dict[str, Any]]:
    scored = [
        row
        for row in snapshot.get("alerts", [])
        if row["state"] in ("breach", "near") and not row.get("informational")
    ]
    scored.sort(
        key=lambda row: (row["state"] != "breach", -float(row.get("ratio", 0.0)), row["metric"])
    )
    return scored[:limit]


def _when(stamp: str, fallback: str = "") -> datetime | None:
    """Parse an ISO timestamp, a date, or a `YYYY-MM-DDTHHMMSSZ` snapshot stem."""
    text = stamp.strip() or fallback.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for pattern in ("%Y-%m-%dT%H%M%SZ", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(text, pattern)
            except ValueError:
                continue
            break
        else:
            return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def previous_snapshot(records: Path, as_of: str) -> tuple[str, dict[str, Any]] | None:
    """The newest snapshot whose own `as_of` is strictly before `as_of`, or None."""
    folder = records / "snapshots"
    cutoff = _when(as_of)
    if not folder.is_dir() or cutoff is None:
        return None
    older: list[tuple[datetime, str, dict[str, Any]]] = []
    for path in folder.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        when = _when(str(data.get("as_of") or ""), path.stem)
        if when is not None and when < cutoff:
            older.append((when, path.stem, data))
    if not older:
        return None
    older.sort(key=lambda row: (row[0], row[1]))
    return (older[-1][1], older[-1][2])


def moved_lines(
    previous: dict[str, Any] | None, current: dict[str, Any], cap: int = 14
) -> list[str]:
    if not previous:
        return ["first snapshot — no previous to compare"]
    found = moves(previous, current)
    lines = [
        f"- {row['metric']}: {fmt(row['before'])} -> {fmt(row['after'])} ({row['change']:+g})"
        for row in found[:cap]
    ]
    if len(found) > cap:
        lines.append(f"- ... and {len(found) - cap} more moved metric(s)")
    return lines or ["nothing moved since the previous snapshot"]


def checked(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The part of a snapshot `--check` compares: the live `hygiene` block is excluded."""
    metrics = dict(snapshot.get("metrics", {}))
    metrics.pop("hygiene", None)
    alerts = [
        row
        for row in snapshot.get("alerts", [])
        if not str(row.get("metric", "")).startswith("hygiene.")
    ]
    keys = ("schema", "as_of", "as_of_date", "ref", "tip", "sources", "rot")
    return {**{key: snapshot.get(key) for key in keys}, "metrics": metrics, "alerts": alerts}


def diff(stored: Any, fresh: Any, prefix: str = "") -> list[str]:
    """Every differing leaf between the committed snapshot and a fresh derivation."""
    if isinstance(stored, dict) and isinstance(fresh, dict):
        out: list[str] = []
        for key in sorted(set(stored) | set(fresh)):
            if key not in stored:
                out.append(f"{prefix}{key}: missing in snapshot (fresh={fresh[key]!r})")
            elif key not in fresh:
                out.append(f"{prefix}{key}: absent from fresh derivation")
            else:
                out.extend(diff(stored[key], fresh[key], f"{prefix}{key}."))
        return out
    if stored != fresh:
        return [f"{prefix.rstrip('.')}: snapshot {stored!r} != fresh {fresh!r}"]
    return []


def _table(title: str, rows: list[tuple[str, str, str]]) -> list[str]:
    head = ["", f"## {title}", "| measure | value | source |", "|---|---|---|"]
    return head + [f"| {name} | {value} | {source} |" for name, value, source in rows]


def _tldr(snapshot: dict[str, Any], risks: list[dict[str, Any]]) -> str:
    m = snapshot["metrics"]
    lanes, reviews, landing = m["lanes"], m["reviews"], m["landing"]
    walls, reds, escapes = m["wall_cost"], m["debt"].get("reds", {}), m["escapes"]
    top = f"{risks[0]['metric']} ({risks[0]['state']})" if risks else "none over threshold"
    return (
        "**TL;DR:** "
        f"{lanes['waiting_clean_kept']} reviewed-clean waiting (oldest "
        f"{lanes['oldest_waiting_lane']} {lanes['oldest_waiting_days']} d), "
        f"blocker rate {int(reviews['blocker_rate'] * 100)}% "
        f"({reviews['blocked']}/{reviews['total']}), "
        f"first-try suite {landing['first_try_batches']}/"
        f"{landing['batches_measured']}, walls {walls['seconds_total']} s total "
        f"({walls['refreshes_per_landing']} refreshes/landing), "
        f"reds live-open {reds.get('live_open', 'n/a')}, "
        f"escapes {escapes['per_landed_lane']}/landing. Top risk: {top}"
    )


def _sections(m: dict[str, Any]) -> list[tuple[str, list[tuple[str, str, str]]]]:
    lanes, reviews, landing = m["lanes"], m["reviews"], m["landing"]
    walls, debt, docs, work = m["wall_cost"], m["debt"], m["docs"], m["worklogs"]
    conflicts, hygiene, suite = m["conflicts"], m["hygiene"], m["suite_green"]
    gate, reds, sizes = m["gate_health"], debt.get("reds", {}), debt["sizes"]
    register = m.get("register", {})
    census, reach, ctx = debt["census"], debt.get("reachable"), debt.get("context_budget", {})
    per_wall = ", ".join(
        f"{name} {w['seconds']} s ({w['state']})" for name, w in walls["walls"].items()
    )
    return [
        (
            "Lanes & queue",
            [
                (
                    "lanes landed (git merges)",
                    f"{lanes['landed_git']} unique / {lanes['landings_git']} landings",
                    "git log --first-parent origin/land/final5",
                ),
                (
                    "reviewed-clean waiting",
                    f"{lanes['waiting_clean_kept']} kept ({lanes['waiting_clean_raw']} raw - "
                    f"{lanes['superseded_waiting']} superseded)",
                    "reviews/*.json + git ancestry",
                ),
                (
                    "oldest waiting",
                    f"{lanes['oldest_waiting_lane'] or '—'} at {lanes['oldest_waiting_days']} d",
                    "commit date of the reviewed sha",
                ),
                (
                    "awaiting re-review (blocked / not-yet-worth-reading)",
                    f"{lanes['awaiting_rereview']} ({lanes['awaiting_superseded']} dropped as "
                    "superseded by a landed replacement)",
                    "reviews/*.json + git ancestry + evidence/workflow/superseded_lanes.json",
                ),
                (
                    "recon cross-check (kept at recon floor)",
                    str(lanes.get("recon_kept_at_recon")),
                    "records/data/land-76-recon.json",
                ),
            ],
        ),
        (
            "Review outcomes",
            [
                (
                    "reviews / verdicts",
                    f"{reviews['total']} ({reviews['verdict_trustworthy']} trustworthy, "
                    f"{reviews['verdict_gap']} gap, {reviews['verdict_not_yet']} not-yet)",
                    "reviews/*.json",
                ),
                (
                    "blocker rate",
                    f"{reviews['blocker_rate']} ({reviews['blocked']} of {reviews['total']} "
                    "carry blockers)",
                    "reviews/*.json",
                ),
                (
                    "blockers per blocked review",
                    f"mean {reviews['blockers_mean']}, median {reviews['blockers_median']} "
                    f"({reviews['blockers_total']} total)",
                    "reviews/*.json",
                ),
                (
                    "re-review",
                    f"{reviews['rereview_families']}/{reviews['family_count']} families "
                    f"({reviews['rereview_rate']}), {reviews['rereview_extra_reviews']} extra "
                    f"reviews, max {reviews['rereview_max_passes']} passes",
                    "file stems -passN",
                ),
                (
                    "follow-ups / could-not-check",
                    f"{reviews['followups_total']} / {reviews['could_not_check_total']}",
                    "reviews/*.json",
                ),
            ],
        ),
        (
            "Landing & suite",
            [
                (
                    "landing batches (measured window)",
                    f"{landing['batches_measured']} batches, {landing['landings_measured']} lanes; "
                    f"mean size {landing['batch_size_mean']}, "
                    f"median {landing['batch_size_median']}, "
                    f"last {landing['last_batch_size']}",
                    "git receipts / lane merges",
                ),
                (
                    "first-try land-suite rate",
                    f"{landing['first_try_rate']} ({landing['first_try_batches']}/"
                    f"{landing['batches_measured']} batches with no fix before receipt); "
                    f"{landing['pre_receipt_fixes']} pre-receipt fixes; "
                    f"{landing['rerun_receipts']} rerun receipt(s)",
                    "git history",
                ),
                (
                    "receipt timing",
                    f"mean {landing['receipt_delay_s_mean']} s from last lane merge, "
                    f"last {landing['receipt_delay_s_last']} s",
                    "commit timestamps",
                ),
                (
                    "last suite receipt",
                    f"{suite['passed']} passed / {suite['skipped']} skipped / "
                    f"{suite['failed']} failed, {suite['seconds']} s, sha {suite['sha'][:9]} "
                    f"(ancestor of ref: {suite['sha_is_ancestor_of_ref']})",
                    "evidence/suite_green.json",
                ),
            ],
        ),
        (
            "Wall cost",
            [
                (
                    "wall re-read seconds",
                    f"total {walls['seconds_total']} s, mean {walls['seconds_mean']} s over "
                    f"{len(walls['walls'])} walls",
                    "scripts/tip_stamps.json",
                ),
                (
                    "wall refreshes",
                    f"{walls['refreshes_measured']} in the measured window "
                    f"({walls['refreshes_total']} all history), "
                    f"{walls['refreshes_per_landing']} per landing",
                    "chore(walls) commits",
                ),
                ("per wall", per_wall, "scripts/tip_stamps.json"),
                (
                    "stale-catch location",
                    f"{walls['stale_catch']['state']}: {walls['stale_catch']['why']}",
                    "—",
                ),
            ],
        ),
        (
            "Gate health",
            [
                (
                    "verify-changed fallback",
                    f"{gate['verify_changed_fallback']['state']} — "
                    f"{gate['verify_changed_fallback']['why']}",
                    "—",
                ),
                (
                    "observer cap hits",
                    f"{gate['cap_hits']['state']} — {gate['cap_hits']['why']}",
                    "—",
                ),
            ],
        ),
        (
            "Debt, docs, worklogs, conflicts, hygiene",
            [
                (
                    "sizes",
                    f"{sizes['over_ceiling']} over ceiling ({sizes['named_debt']} named debt, "
                    f"{sizes['unrecorded_over_ceiling']} unrecorded), "
                    f"{sizes['over_budget']} over recorded budget, "
                    f"{sizes['files_in_scope']} files in scope",
                    "check_sizes.tracked_files + size_budgets.json",
                ),
                (
                    "reds ledger",
                    f"open {reds.get('open', 'n/a')}, fixed {reds.get('fixed', 'n/a')}, "
                    f"accepted {reds.get('accepted_live', 'n/a')} live / "
                    f"{reds.get('accepted_expired', 'n/a')} expired, "
                    f"live-open {reds.get('live_open', 'n/a')}",
                    "evidence/reds.jsonl",
                ),
                (
                    "pre-existing issues",
                    f"{debt['preexisting'].get('rows', 'n/a')} rows, "
                    f"{debt['preexisting'].get('ready_or_running', 'n/a')} ready/running",
                    "PREEXISTING-ISSUES.md",
                ),
                (
                    "census / reachable",
                    f"universe {census.get('universe')}, orphans {census.get('orphans')}, "
                    f"view share {census.get('view_share')}, "
                    f"unclassified {census.get('unclassified')}; reachable {reach}; "
                    f"EXPECTED {debt.get('expected_scripts')}",
                    "census.json / reachable_pins.json",
                ),
                (
                    "context budget",
                    f"{ctx.get('pinned', 'n/a')} pinned accepted violation(s)",
                    "context-budget-baseline.json",
                ),
                (
                    "doc freshness",
                    f"{docs.get('verified_pages', 'n/a')} verified, "
                    f"{docs.get('expired', 'n/a')} expired, {docs.get('stale', 'n/a')} stale, "
                    f"{docs.get('unverified', 'n/a')} unverified",
                    "check_doc_freshness x git",
                ),
                (
                    "worklogs",
                    f"{work.get('files', 'n/a')} files, {work.get('with_log', 'n/a')} with LOG, "
                    f"{work.get('with_section10', 'n/a')} with §10; landed coverage "
                    f"{work.get('landed_coverage', 'n/a')} (recent 20: "
                    f"{work.get('recent20_coverage', 'n/a')}); "
                    f"observed wall {work.get('observed_wall')}",
                    "evidence/worklogs/lanes/*.md",
                ),
                (
                    "recon conflicts",
                    f"{conflicts.get('lanes_conflicting', 'n/a')}/"
                    f"{conflicts.get('lanes', 'n/a')} lanes conflict, "
                    f"{conflicts.get('events_total', 'n/a')} trials "
                    f"({conflicts.get('events_per_lane', 'n/a')}/lane); "
                    f"top {conflicts.get('top_files')}",
                    "land-76-recon.json",
                ),
                (
                    "SELF-IMPROVE landed-row drift",
                    f"{register.get('landed_drift', 'n/a')} row(s) name landed work without "
                    "landed / in review / superseded"
                    + (
                        f" (rows {register.get('landed_drift_rows')})"
                        if register.get("landed_drift_rows")
                        else ""
                    ),
                    "SELF-IMPROVE.md x git ancestry",
                ),
                (
                    "hygiene (live)",
                    f"{hygiene['branches']} branches ({hygiene['lane_branches']} lane/*), "
                    f"{hygiene['worktrees']} worktrees, {hygiene['free_disk_gb']} GB free",
                    "git branch/worktree, disk",
                ),
            ],
        ),
    ]


def scoreboard(
    snapshot: dict[str, Any], previous: dict[str, Any] | None, previous_date: str
) -> str:
    m = snapshot["metrics"]
    risks = top_risks(snapshot)
    lines = [
        f"# Workflow eval — {snapshot['as_of_date']} "
        f"(origin/land/final5 @ {str(snapshot['tip'])[:9]})",
        "",
        _tldr(snapshot, risks),
        "",
        f"Derived from artefacts at {snapshot['as_of']}; thresholds in "
        f"scripts/workflow_eval_rules.json ({len(snapshot.get('alerts', []))} rows). Every figure "
        "has a source column; hygiene is a live reading at write time and is not "
        "compared by --check.",
    ]
    for title, rows in _sections(m):
        lines += _table(title, rows)
    lines += ["", "## Top 3 rot risks"]
    if risks:
        for position, row in enumerate(risks, 1):
            lines.append(
                f"{position}. **{row['metric']}** = {fmt(row['value'])} "
                f"(limit {row['direction']} {row['limit']}, ratio {row['ratio']}, {row['state']}) "
                f"— {row['brief']} _({row['why']})_"
            )
    else:
        lines.append(
            "none: every threshold in scripts/workflow_eval_rules.json is inside its limit"
        )
    escapes = m["escapes"]
    lines += ["", "## Escapes proxy (post-receipt fixes)", ""]
    lines.append(
        f"{escapes['post_receipt_fixes']} fix(...) commit(s) landed after a chore(receipt) in the "
        f"measured window = {escapes['per_landed_lane']} per landed lane. "
        f"Definition: {escapes['definition']}."
    )
    lines += [f"- {sample}" for sample in escapes["samples"]]
    lines += [
        "",
        "## Deltas vs previous snapshot" + (f" ({previous_date})" if previous else ""),
        "",
    ]
    lines += moved_lines(previous, snapshot)
    rot = snapshot.get("rot", {})
    lines += ["", "## SELF-IMPROVE.md rows (read, never auto-claimed)", ""]
    if rot.get("self_improve_rows"):
        lines += [
            "| # | fix state (from its own cell) | measured by | fix cell |",
            "|---:|---|---|---|",
        ]
        lines += [
            f"| {row['n']} | {row['fix_state']} | {row['measured_by'] or '—'} | {row['fix']} |"
            for row in rot["self_improve_rows"]
        ]
        open_rows = rot.get("open_rows", 0)
        total_rows = len(rot["self_improve_rows"])
        lines += [
            "",
            f"Open rows (fix cell does not say landed): {open_rows} of {total_rows} "
            f"— {rot.get('fix_states')}",
        ]
        drift = rot.get("landed_drift_rows") or []
        if drift:
            lines += [
                "",
                f"Landed-row drift: {len(drift)} row(s) name work already in the floor's history "
                "but the fix cell says neither landed, in review nor superseded:",
            ]
            lines += [
                f"- row {row['n']}: {', '.join(row['named'])} — {row['fix']}" for row in drift
            ]
    else:
        lines.append(f"not measured: {rot.get('why', 'SELF-IMPROVE.md absent')}")
    lines.append("")
    return "\n".join(lines)
