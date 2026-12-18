"""The process eval: how well is the machine running, derived from artefacts and never typed.

`uv run python scripts/workflow_eval.py` reads what a night of lanes already
leaves behind -- `harness-local/agent-workflow/reviews/*.json`, the git first-parent history of
`origin/land/final5` (lane merges are landings, `chore(receipt)` commits are the land-suite green,
`fix(...)` commits before a receipt are a batch's fixes, ones after it are escapes),
`scripts/tip_stamps.json` seconds, `evidence/suite_green.json`, `evidence/projection/census.json`,
`evidence/reds.jsonl`, `evidence/worklogs/lanes/*.md` LOG blocks, the recon conflict table, the
worktree/branch/disk counts and `SELF-IMPROVE.md`'s rows -- and writes one page a manager reads:

    <records>/latest.md              scoreboard, deltas vs the previous snapshot, top 3 rot risks
    <records>/latest.json            the figures as data, every figure with its source
    <records>/snapshots/<STAMP>.json one UTC-timestamped snapshot per run, so same-day runs survive

`harness-local/agent-workflow` is a per-worktree copy: the reviews, SELF-IMPROVE, pre-existing
issues, recon table and default records are read from the **shared checkout** resolved by
`harness.core.home.shared_checkout` (the `<git-dir>/tea-shared-checkout` pointer / lake test),
never from this worktree's copy. `--inputs <agent-workflow dir>` overrides it for scratch runs and
is refused (exit 2) when it points at a linked worktree's local copy; `--root` names the checkout
whose tracked artefacts and git history are measured.

`--check` re-derives at the snapshot's own `as_of` and refuses drift (exit 1, naming the metric);
the live `hygiene` block (branches, worktrees, free disk) is not compared. `--delta` prints what
moved since the previous snapshot by `as_of`, so two runs on the same day compare to each other.
Thresholds and the rot-row -> metric map are data (`scripts/workflow_eval_rules.json`); rendering is
`scripts/workflow_eval_page.py`.

| exit | means |
| ---- | ----- |
| 0 | written, checked clean, or delta printed |
| 1 | `--check` drift: a derived metric or latest.md no longer matches this tree |
| 2 | NOT MEASURED: missing reviews/receipt/snapshot/rules, or a worktree-local `--inputs` copy |

**What it cannot see.** A lane that failed and left no review/worklog; a defect fixed inside a lane
branch before landing; gate fallback/cap costs (nothing persists `land_check`'s stage output -- the
metric prints NOT MEASURED with that reason, never a zero); reviewer time; whether a "trustworthy"
verdict was earned. Escape is a proxy: post-receipt `fix(...)` commits per landed lane.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import workflow_eval_evidence as evidence  # noqa: E402  # pyrefly: ignore[missing-import]
import workflow_eval_page as page  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.home import shared_checkout  # noqa: E402  # pyrefly: ignore[missing-import]

LOCAL = Path("harness-local/agent-workflow")
DEFAULT_REF = "origin/land/final5"
DEFAULT_RULES = SCRIPTS / "workflow_eval_rules.json"
#: Tracked supersession ledger: blocked review lane -> the lane whose merge replaced its work.
SUPERSEDED_REL = Path("evidence/workflow/superseded_lanes.json")
LANDABLE = ("trustworthy", "trustworthy with the stated gap")
LANE_RE = re.compile(r"^Merge (?:branch ')?lane/([^ ']+)")
RECEIPT_RE = re.compile(r"^chore\(receipt\)")
FIX_RE = re.compile(r"^fix[:(]")
WALL_RE = re.compile(r"^chore\(walls\)")
SUITE_RE = re.compile(r"(\d+) passed, (\d+) skipped, (\d+) failed, ([\d.]+) s")
PASS_RE = re.compile(r"-pass\d+$")
EXPECTED_RE = re.compile(r"^EXPECTED\s*=\s*(\d+)", re.MULTILINE)


class Unmeasured(Exception):
    """A source this run cannot read: exit 2, never an invented zero."""


def _git(root: Path, *args: str) -> str:
    done = proc.run(["git", *args], cwd=root, timeout=120)
    return done.stdout.strip() if done.code == 0 else ""


def _ancestor(root: Path, sha: str, ref: str) -> bool:
    return (
        proc.run(["git", "merge-base", "--is-ancestor", sha, ref], cwd=root, timeout=60).code == 0
    )


def _json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _r(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _lane(subject: str) -> str:
    """The lane name a landing subject names, or "" — one match, narrowed for the type check."""
    hit = LANE_RE.match(subject)
    return hit.group(1) if hit else ""


def inputs_root(root: Path, explicit: Path | None) -> tuple[Path, str]:
    """The shared `agent-workflow` input root (never a worktree-local copy) and how it resolved."""
    shared = shared_checkout(root).resolve()
    default = (shared / LOCAL).resolve()
    if explicit is None:
        if (root / ".git").is_file() and shared == root.resolve():
            raise Unmeasured(
                f"NOT MEASURED: shared checkout resolved to this linked worktree ({root}); "
                "register the shared store in <git-dir>/tea-shared-checkout or pass --inputs"
            )
        return default, "shared checkout"
    chosen = explicit.resolve()
    checkout = next((p for p in (chosen, *chosen.parents) if (p / ".git").exists()), None)
    if checkout is not None and (checkout / ".git").is_file() and checkout.resolve() != shared:
        raise Unmeasured(
            f"NOT MEASURED: --inputs {chosen} is a worktree-local copy; "
            f"the shared store is {default} (omit --inputs to use it)"
        )
    return chosen, "explicit --inputs"


def _replacement_merge(root: Path, inputs: Path, by: str, ref: str) -> str:
    """The merge sha proving `by` landed in `ref`, or "" when git cannot prove it.

    Reads the lane branch tip first (a merged `lane/<by>` ref is an ancestor of the floor), then
    the replacement's reviewed sha in `reviews/<by>.json`. No proof -> the claim stays counted.
    """
    for name in (f"refs/heads/lane/{by}", f"refs/remotes/origin/lane/{by}"):
        tip = _git(root, "rev-parse", "--verify", name)
        if tip and _ancestor(root, tip, ref):
            return tip
    review = _json(inputs / "reviews" / f"{by}.json")
    sha = str(review.get("sha", "")) if isinstance(review, dict) else ""
    full = _git(root, "rev-parse", f"{sha}^{{commit}}") if sha else ""
    if full and _ancestor(root, full, ref):
        return full
    return ""


def load_superseded(root: Path, inputs: Path, ref: str) -> dict[str, Any]:
    """Read `evidence/workflow/superseded_lanes.json` and verify every claim with git.

    A claim (`lane` -> `by`) excludes a waiting review only when `by`'s merge is an ancestor of
    `ref`; an unverifiable claim is named and stays counted. The file is tracked data, one owner.
    """
    data = _json(root / SUPERSEDED_REL)
    if not isinstance(data, dict) or not isinstance(data.get("superseded"), list):
        return {
            "state": "not measured",
            "why": f"{SUPERSEDED_REL} is absent or unreadable",
            "rows": 0,
            "verified": {},
            "unverified": [],
        }
    verified: dict[str, dict[str, str]] = {}
    unverified: list[str] = []
    for claim in data["superseded"]:
        if not isinstance(claim, dict):
            continue
        lane = str(claim.get("lane", "")).strip().removeprefix("lane/")
        by = str(claim.get("by", "")).strip().removeprefix("lane/")
        if not lane or not by:
            continue
        merge = _replacement_merge(root, inputs, by, ref)
        if merge:
            verified[lane] = {
                "by": by,
                "merge": merge,
                "evidence": " ".join(str(claim.get("evidence", "")).split()),
            }
        else:
            unverified.append(lane)
    return {
        "state": "read",
        "rows": len(data["superseded"]),
        "verified": verified,
        "unverified": sorted(unverified),
    }


def derive_reviews(
    root: Path, inputs: Path, ref: str, as_of: datetime
) -> tuple[dict[str, Any], dict[str, Any]]:
    folder = inputs / "reviews"
    if not folder.is_dir():
        raise Unmeasured(f"NOT MEASURED: no reviews tree at {folder}")
    cutoff = as_of.timestamp()
    files = sorted(path for path in folder.glob("*.json") if path.stat().st_mtime <= cutoff)
    if not files:
        raise Unmeasured(f"NOT MEASURED: no review verdicts under {folder} at or before as_of")
    rows: list[dict[str, Any]] = []
    verdicts: Counter[str] = Counter()
    families: dict[str, list[str]] = {}
    unresolved = 0
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise Unmeasured(f"NOT MEASURED: unreadable verdict {path.name}: {exc}") from exc
        sha = str(data.get("sha", ""))
        full = _git(root, "rev-parse", f"{sha}^{{commit}}") if sha else ""
        unresolved += 0 if full else 1
        verdict = str(data.get("verdict", ""))
        blockers = data.get("blockers") or []
        verdicts[verdict] += 1
        families.setdefault(PASS_RE.sub("", path.stem), []).append(path.stem)
        rows.append(
            {
                "file": path.stem,
                "verdict": verdict,
                "full": full,
                "blockers": len(blockers) if isinstance(blockers, list) else 0,
                "followups": len(data.get("followups") or []),
                "could_not_check": len(data.get("could_not_check") or []),
                "ancestor": bool(full) and _ancestor(root, full, ref),
            }
        )
    total = len(rows)
    blocked = [r for r in rows if r["blockers"]]
    counts = [r["blockers"] for r in blocked]
    landable = [r for r in rows if r["verdict"] in LANDABLE and not r["blockers"]]
    waiting_raw = [r for r in landable if r["full"] and not r["ancestor"]]
    kept = [
        r
        for r in waiting_raw
        if not any(
            o["full"] != r["full"] and _ancestor(root, r["full"], o["full"]) for o in waiting_raw
        )
    ]
    awaiting = [r for r in rows if r["full"] and not r["ancestor"] and r not in landable]
    ledger = load_superseded(root, inputs, ref)
    claims = ledger["verified"]
    awaiting_superseded = [r["file"] for r in awaiting if r["file"] in claims]
    awaiting_kept = [r for r in awaiting if r["file"] not in claims]
    ages: list[tuple[float, str]] = []
    for row in kept:
        out = _git(root, "show", "-s", "--format=%ct", row["full"])
        if out.isdigit():
            stamp = datetime.fromtimestamp(int(out), UTC)
            ages.append(((as_of - stamp).total_seconds() / 86400, row["file"]))
    ages.sort(reverse=True)
    multi = [stems for stems in families.values() if len(stems) > 1]
    reviews = {
        "total": total,
        "unresolved_sha": unresolved,
        "blocked": len(blocked),
        "blocker_rate": _r(len(blocked) / total),
        "blockers_total": sum(counts),
        "blockers_mean": _r(statistics.mean(counts), 2) if counts else 0.0,
        "blockers_median": _r(statistics.median(counts), 2) if counts else 0.0,
        "followups_total": sum(r["followups"] for r in rows),
        "could_not_check_total": sum(r["could_not_check"] for r in rows),
        "verdict_trustworthy": verdicts.get("trustworthy", 0),
        "verdict_gap": verdicts.get(LANDABLE[1], 0),
        "verdict_not_yet": verdicts.get("not yet worth reading", 0),
        "family_count": len(families),
        "rereview_families": len(multi),
        "rereview_rate": _r(len(multi) / len(families)),
        "rereview_extra_reviews": sum(len(stems) - 1 for stems in multi),
        "rereview_max_passes": max((len(stems) for stems in families.values()), default=0),
    }
    lanes = {
        "reviews_total": total,
        "reviews_on_landed_tips": sum(1 for r in rows if r["ancestor"]),
        "waiting_clean_raw": len(waiting_raw),
        "waiting_clean_kept": len(kept),
        "superseded_waiting": len(waiting_raw) - len(kept),
        "awaiting_rereview": len(awaiting_kept),
        "awaiting_superseded": len(awaiting_superseded),
        "awaiting_superseded_lanes": awaiting_superseded,
        "awaiting_unverified_claims": list(ledger["unverified"]),
        "superseded_claims": int(ledger.get("rows", 0)),
        "oldest_waiting_lane": ages[0][1] if ages else "",
        "oldest_waiting_days": _r(ages[0][0], 2) if ages else 0.0,
    }
    return reviews, lanes


def derive_git(root: Path, ref: str) -> dict[str, Any]:
    raw = _git(root, "log", "--first-parent", "--format=%H|%ct|%s", ref)
    if not raw:
        raise Unmeasured(f"NOT MEASURED: no first-parent history at {ref}")
    rows = [
        (sha, int(ts), subject)
        for sha, ts, subject in (line.split("|", 2) for line in raw.splitlines())
    ]
    rows.reverse()
    receipts = [i for i, row in enumerate(rows) if RECEIPT_RE.match(row[2])]
    if not receipts:
        raise Unmeasured(f"NOT MEASURED: no chore(receipt) commit is an ancestor of {ref}")
    first = receipts[0]
    landed_all = [lane for lane in (_lane(row[2]) for row in rows) if lane]
    measured = rows[first + 1 :]
    landings_measured = sum(1 for row in measured if LANE_RE.match(row[2]))
    batches: list[dict[str, Any]] = []
    reruns = 0
    prev = first
    for index in receipts[1:]:
        segment = rows[prev + 1 : index + 1]
        lanes = [lane for lane in (_lane(row[2]) for row in segment) if lane]
        fixes = [row[2] for row in segment if FIX_RE.match(row[2])]
        lane_ts = [row[1] for row in segment if LANE_RE.match(row[2])]
        suite = SUITE_RE.search(rows[index][2])
        if lanes:
            batches.append(
                {
                    "receipt": rows[index][0][:9],
                    "size": len(lanes),
                    "fixes": len(fixes),
                    "first_try": not fixes,
                    "suite_seconds": float(suite.group(4)) if suite else None,
                    "receipt_delay_s": rows[index][1] - max(lane_ts) if lane_ts else 0,
                }
            )
        else:
            reruns += 1
        prev = index
    post_fixes: list[str] = []
    for index in receipts:
        end = next((other for other in receipts if other > index), len(rows))
        post_fixes.extend(row[2] for row in rows[index + 1 : end] if FIX_RE.match(row[2]))
    sizes = [batch["size"] for batch in batches]
    delays = [batch["receipt_delay_s"] for batch in batches]
    first_try = sum(1 for batch in batches if batch["first_try"])
    landing = {
        "batches_measured": len(batches),
        "landings_measured": landings_measured,
        "batch_sizes": sizes,
        "batch_size_mean": _r(statistics.mean(sizes), 2) if sizes else 0.0,
        "batch_size_median": _r(statistics.median(sizes), 2) if sizes else 0.0,
        "last_batch_size": sizes[-1] if sizes else 0,
        "first_try_batches": first_try,
        "first_try_rate": _r(first_try / len(batches)) if batches else 0.0,
        "pre_receipt_fixes": sum(batch["fixes"] for batch in batches),
        "rerun_receipts": reruns,
        "receipt_delay_s_mean": _r(statistics.mean(delays), 1) if delays else 0.0,
        "receipt_delay_s_last": _r(delays[-1], 1) if delays else 0.0,
        "suite_seconds_last": batches[-1]["suite_seconds"] if batches else None,
    }
    escapes = {
        "definition": (
            "first-parent fix(...) commits landing after a chore(receipt), "
            "per landed lane in the same window"
        ),
        "post_receipt_fixes": len(post_fixes),
        "samples": post_fixes[-3:],
        "per_landed_lane": _r(len(post_fixes) / landings_measured, 3) if landings_measured else 0.0,
    }
    return {
        "landing": landing,
        "escapes": escapes,
        "landed_lanes": landed_all,
        "landed_unique": len(list(dict.fromkeys(landed_all))),
        "landings_git": len(landed_all),
        "walls_total": sum(1 for row in rows if WALL_RE.match(row[2])),
        "walls_measured": sum(1 for row in measured if WALL_RE.match(row[2])),
        "tip_sha": rows[-1][0],
    }


def derive_walls(root: Path, git_info: dict[str, Any]) -> dict[str, Any]:
    data = _json(root / "scripts" / "tip_stamps.json")
    if not isinstance(data, dict) or not isinstance(data.get("wall"), dict):
        raise Unmeasured("NOT MEASURED: scripts/tip_stamps.json has no wall table")
    walls = data["wall"]
    seconds = [
        float(e["seconds"]) for e in walls.values() if isinstance(e.get("seconds"), (int, float))
    ]
    if not seconds:
        raise Unmeasured("NOT MEASURED: no wall seconds in scripts/tip_stamps.json")
    landings = git_info["landing"]["landings_measured"]
    return {
        "seconds_total": _r(sum(seconds), 1),
        "seconds_mean": _r(statistics.mean(seconds), 2),
        "walls": {
            name: {
                "seconds": float(e.get("seconds", 0.0)),
                "state": str(e.get("state", "")),
                "sha": str(e.get("sha", "")),
                "inputs": str(e.get("inputs", "")),
            }
            for name, e in sorted(walls.items())
        },
        "refreshes_total": git_info["walls_total"],
        "refreshes_measured": git_info["walls_measured"],
        "refreshes_per_landing": _r(git_info["walls_measured"] / landings, 3) if landings else 0.0,
        "stale_catch": {
            "state": "not measured",
            "why": "a stale stamp caught before the push leaves no artefact at the ref",
        },
    }


def _lookup(metrics: dict[str, Any], dotted: str) -> Any:
    node: Any = metrics
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def derive_alerts(metrics: dict[str, Any], rules: dict[str, Any]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for row in rules.get("thresholds", []):
        metric, direction, limit = (
            str(row.get("metric", "")),
            str(row.get("direction", "max")),
            row.get("limit"),
        )
        value = _lookup(metrics, metric)
        base = {
            "metric": metric,
            "direction": direction,
            "limit": limit,
            "why": row.get("why", ""),
            "brief": row.get("brief", ""),
            "informational": bool(row.get("informational", False)),
        }
        numeric = (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and isinstance(limit, (int, float))
        )
        if not numeric:
            alerts.append({**base, "value": None, "ratio": 0.0, "state": "not measured"})
            continue
        if direction == "min":
            breach = value < limit
            ratio = round(limit / value, 3) if value > 0 else (2.0 if breach else 0.0)
        else:
            breach = value > limit
            # A zero-limit target has no meaningful multiple: any positive count breaches, but its
            # ratio is capped at 1.0 so it cannot mask a proportional breach elsewhere.
            ratio = (1.0 if value > 0 else 0.0) if limit == 0 else round(value / limit, 3)
        state = "breach" if breach else ("near" if ratio >= 0.8 else "ok")
        alerts.append({**base, "value": value, "ratio": ratio, "state": state})
    return alerts


def derive(
    root: Path,
    inputs: Path,
    ref: str,
    as_of: datetime,
    rules: dict[str, Any],
    how: str = "shared checkout",
) -> dict[str, Any]:
    reviews, lane_reviews = derive_reviews(root, inputs, ref, as_of)
    git_info = derive_git(root, ref)
    walls = derive_walls(root, git_info)
    suite_data = _json(root / "evidence" / "suite_green.json")
    if not isinstance(suite_data, dict):
        raise Unmeasured("NOT MEASURED: evidence/suite_green.json is absent or unreadable")
    suite_sha = str(suite_data.get("sha", ""))
    suite = {
        "sha": suite_sha,
        "digest": str(suite_data.get("digest", "")),
        "passed": int(suite_data.get("passed", 0)),
        "failed": int(suite_data.get("failed", 0)),
        "skipped": int(suite_data.get("skipped", 0)),
        "seconds": float(suite_data.get("seconds", 0.0)),
        "when": str(suite_data.get("when", "")),
        "sha_is_ancestor_of_ref": bool(suite_sha) and _ancestor(root, suite_sha, ref),
    }
    debt = evidence.derive_debt(root, as_of.date(), inputs)
    docs = evidence.derive_docs(root, as_of.date())
    worklogs = evidence.derive_worklogs(root, git_info["landed_lanes"])
    conflicts = evidence.derive_conflicts(inputs)
    rot = evidence.derive_rot(inputs, rules, root, ref)
    metrics = {
        "lanes": {
            "landed_git": git_info["landed_unique"],
            "landings_git": git_info["landings_git"],
            **lane_reviews,
            "recon_kept_at_recon": conflicts.get("kept") if isinstance(conflicts, dict) else None,
        },
        "reviews": reviews,
        "landing": git_info["landing"],
        "escapes": git_info["escapes"],
        "wall_cost": walls,
        "gate_health": {
            "verify_changed_fallback": {
                "state": "not measured",
                "why": (
                    "land_check prints its stage lines to stdout and persists no receipt (the "
                    "observer runs row has no argv column) — follow-up brief: land_check writes a "
                    "per-stage gate row naming selected vs whole-suite"
                ),
            },
            "cap_hits": {
                "state": "not measured",
                "why": (
                    "no done artefact records an observer cap exit (124 / memguard); the observer "
                    "wraps land-suite only and its runs row records counts, not argv or a kill "
                    "reason — follow-up brief: land_check writes a per-stage gate row"
                ),
            },
        },
        "suite_green": suite,
        "debt": debt,
        "docs": docs,
        "worklogs": worklogs,
        "conflicts": conflicts,
        "hygiene": evidence.derive_hygiene(root),
        "register": {
            "landed_drift": rot.get("landed_drift"),
            "landed_drift_rows": [row["n"] for row in rot.get("landed_drift_rows", [])],
        },
    }
    sources = {
        "inputs": {"agent_workflow": str(inputs), "resolved": how},
        "reviews": {"path": str(LOCAL / "reviews"), "files": reviews["total"]},
        "git": {"ref": ref, "tip": git_info["tip_sha"]},
        "tip_stamps": {"path": "scripts/tip_stamps.json", "walls": len(walls["walls"])},
        "suite_green": {"path": "evidence/suite_green.json", "sha": suite["sha"]},
        "census": {"path": "evidence/projection/census.json"},
        "reds": {"path": "evidence/reds.jsonl"},
        "worklogs": {"path": "evidence/worklogs/lanes", "files": worklogs.get("files", 0)},
        "recon": {"path": str(LOCAL / "records/data/land-76-recon.json")},
        "superseded": {
            "path": str(SUPERSEDED_REL),
            "rows": lane_reviews.get("superseded_claims", 0),
            "verified": lane_reviews.get("awaiting_superseded", 0),
            "unverified": len(lane_reviews.get("awaiting_unverified_claims", [])),
        },
        "rules": {
            "path": "scripts/workflow_eval_rules.json",
            "thresholds": len(rules.get("thresholds", [])),
        },
    }
    return {
        "schema": 1,
        "instrument": "workflow_eval",
        "as_of": as_of.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "as_of_date": as_of.astimezone(UTC).date().isoformat(),
        "ref": ref,
        "tip": git_info["tip_sha"],
        "sources": sources,
        "metrics": metrics,
        "alerts": derive_alerts(metrics, rules),
        "rot": rot,
    }


def _stamp(as_of: str) -> str:
    """UTC snapshot filename stem: `YYYY-MM-DDTHHMMSSZ`, sortable and collision-free per second."""
    return as_of.replace(":", "")


def write_snapshot(
    root: Path,
    inputs: Path,
    records: Path,
    ref: str,
    rules: dict[str, Any],
    as_of: datetime,
    how: str = "shared checkout",
) -> dict[str, Any]:
    snapshot = derive(root, inputs, ref, as_of, rules, how)
    previous = page.previous_snapshot(records, snapshot["as_of"])
    text = page.scoreboard(
        snapshot, previous[1] if previous else None, previous[0] if previous else ""
    )
    records.mkdir(parents=True, exist_ok=True)
    (records / "snapshots").mkdir(exist_ok=True)
    body = json.dumps(snapshot, indent=1) + "\n"
    (records / "latest.json").write_text(body, encoding="utf-8")
    (records / "snapshots" / f"{_stamp(snapshot['as_of'])}.json").write_text(body, encoding="utf-8")
    (records / "latest.md").write_text(text, encoding="utf-8")
    return snapshot


def check_snapshot(
    root: Path,
    inputs: Path,
    records: Path,
    ref: str,
    rules: dict[str, Any],
    how: str = "shared checkout",
    allow_behind: bool = False,
) -> int:
    stored = _json(records / "latest.json")
    if not isinstance(stored, dict):
        print(
            f"NOT MEASURED: no committed snapshot at {records / 'latest.json'} — run --write first",
            file=sys.stderr,
        )
        return 2
    floor = _git(root, "rev-parse", f"{ref}^{{commit}}")
    if not floor:
        print(f"NOT MEASURED: cannot resolve the floor ref {ref}", file=sys.stderr)
        return 2
    stored_tip = str(stored.get("tip", ""))
    behind = not stored_tip or (stored_tip != floor and _ancestor(root, stored_tip, ref))
    if behind and not allow_behind:
        print(
            f"workflow_eval: STALE — snapshot at {stored_tip[:9] or 'unknown'}, "
            f"floor {floor[:9]} — run workflow_eval",
            file=sys.stderr,
        )
        return 1
    try:
        as_of = datetime.fromisoformat(str(stored["as_of"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        print("NOT MEASURED: snapshot has no usable as_of", file=sys.stderr)
        return 2
    fresh = derive(root, inputs, ref, as_of, rules, how)
    drift_rows = fresh.get("rot", {}).get("landed_drift_rows", [])
    if drift_rows:
        print(
            f"workflow_eval: SELF-IMPROVE landed-row drift — {len(drift_rows)} row(s) name "
            "landed work but the fix cell says neither landed, in review nor superseded "
            "(reported, never rewritten):"
        )
        for row in drift_rows:
            print(f"  row {row['n']}: {', '.join(row['named'])} — {row['fix']}")
    problems = page.diff(page.checked(stored), page.checked(fresh))
    previous = page.previous_snapshot(records, str(stored.get("as_of", "")))
    rendered = page.scoreboard(
        stored, previous[1] if previous else None, previous[0] if previous else ""
    )
    md = records / "latest.md"
    if not md.is_file():
        problems.append("latest.md: missing next to latest.json")
    elif md.read_text(encoding="utf-8") != rendered:
        problems.append("latest.md: bytes differ from render(stored snapshot)")
    if problems:
        print(
            f"workflow_eval: DRIFT — {len(problems)} divergence(s) from this tree:", file=sys.stderr
        )
        for line in problems[:12]:
            print(f"  {line}", file=sys.stderr)
        if len(problems) > 12:
            print(f"  ... and {len(problems) - 12} more", file=sys.stderr)
        return 1
    print(
        "workflow_eval: snapshot matches this tree "
        f"(as_of {stored['as_of_date']}, tip {str(stored['tip'])[:9]})"
    )
    return 0


def delta_view(records: Path) -> int:
    stored = _json(records / "latest.json")
    if not isinstance(stored, dict):
        print(
            f"NOT MEASURED: no committed snapshot at {records / 'latest.json'} — run --write first",
            file=sys.stderr,
        )
        return 2
    previous = page.previous_snapshot(records, str(stored.get("as_of", "")))
    print(
        f"workflow_eval delta — {stored.get('as_of', stored.get('as_of_date'))}"
        + (f" vs {previous[0]}" if previous else "")
    )
    for line in page.moved_lines(previous[1] if previous else None, stored, cap=200):
        print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--write", action="store_true", help="derive and write latest.{md,json} + snapshot"
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="verify the committed snapshot equals a fresh derivation",
    )
    mode.add_argument(
        "--delta", action="store_true", help="print what moved since the previous snapshot"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="checkout whose tracked artefacts and git history are measured (default: this repo)",
    )
    parser.add_argument(
        "--inputs",
        type=Path,
        default=None,
        help=(
            "agent-workflow input dir with reviews/ and SELF-IMPROVE.md "
            "(default: shared checkout's harness-local/agent-workflow)"
        ),
    )
    parser.add_argument(
        "--records",
        type=Path,
        default=None,
        help="records dir (default: <inputs>/records/workflow-eval)",
    )
    parser.add_argument(
        "--rules",
        type=Path,
        default=None,
        help="thresholds/rot map (default: scripts/workflow_eval_rules.json)",
    )
    parser.add_argument(
        "--ref", default=DEFAULT_REF, help=f"release-train ref (default: {DEFAULT_REF})"
    )
    parser.add_argument(
        "--allow-behind",
        action="store_true",
        help="with --check: compare even when the snapshot tip is behind the floor (intentional)",
    )
    parser.add_argument("--now", default=None, help="as_of ISO timestamp (default: now UTC)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        inputs, how = inputs_root(root, args.inputs)
    except Unmeasured as exc:
        print(str(exc), file=sys.stderr)
        return 2
    records = (args.records or (inputs / "records" / "workflow-eval")).resolve()
    rules_path = (args.rules or (root / DEFAULT_RULES.relative_to(ROOT))).resolve()
    rules = _json(rules_path)
    if not isinstance(rules, dict):
        print(f"NOT MEASURED: rules data absent or unreadable at {rules_path}", file=sys.stderr)
        return 2
    if args.delta:
        return delta_view(records)
    if args.check:
        try:
            return check_snapshot(
                root, inputs, records, args.ref, rules, how, allow_behind=args.allow_behind
            )
        except Unmeasured as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if args.now:
        try:
            as_of = datetime.fromisoformat(args.now.replace("Z", "+00:00"))
        except ValueError:
            print(f"NOT MEASURED: --now {args.now!r} is not an ISO timestamp", file=sys.stderr)
            return 2
        as_of = as_of.replace(tzinfo=UTC) if as_of.tzinfo is None else as_of
    else:
        as_of = datetime.now(UTC)
    try:
        snapshot = write_snapshot(root, inputs, records, args.ref, rules, as_of, how)
    except Unmeasured as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(
        f"workflow_eval: wrote {records / 'latest.md'} + latest.json + "
        f"snapshots/{_stamp(snapshot['as_of'])}.json "
        f"(as_of {snapshot['as_of']}, tip {snapshot['tip'][:9]}, inputs {inputs})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
