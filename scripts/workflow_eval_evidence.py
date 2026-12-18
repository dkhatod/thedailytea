"""Evidence-file derivations for `scripts/workflow_eval.py`.

Each function reads one artefact a night of lanes leaves on disk -- `scripts/size_budgets.json`,
`evidence/reds.jsonl`, `PREEXISTING-ISSUES.md`, `census.json`, `reachable_pins.json`,
`context-budget-baseline.json`, `check_doc_freshness`, `evidence/worklogs/lanes/*.md`, the recon
conflict table, `SELF-IMPROVE.md` -- and returns figures with their source. A source that is absent
returns a `state: not measured` row with its reason, never an invented zero.
"""

from __future__ import annotations

import json
import re
import shutil
import statistics
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

EXPECTED_RE = re.compile(r"^EXPECTED\s*=\s*(\d+)", re.MULTILINE)


def _json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _r(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _git(root: Path, *args: str) -> str:
    done = proc.run(["git", *args], cwd=root, timeout=120)
    return done.stdout.strip() if done.code == 0 else ""


def derive_debt(root: Path, as_of_date: date, inputs: Path) -> dict[str, Any]:
    import check_sizes  # pyrefly: ignore[missing-import] - a sibling script

    budgets = _json(root / "scripts" / "size_budgets.json") or {}
    small = getattr(check_sizes, "SMALL_FILE_LINES", 100)
    files = check_sizes.tracked_files(root)
    over_ceiling = over_budget = named = unrecorded = 0
    for rel, size, ceiling in files:
        if size < small:
            continue
        budget = budgets.get(rel, ceiling)
        budget = ceiling if budget < small else budget
        over_budget += size > budget
        if size > ceiling:
            over_ceiling += 1
            named += rel in budgets
            unrecorded += rel not in budgets
    ledger = root / "evidence" / "reds.jsonl"
    reds: dict[str, Any] = {"state": "not measured", "why": "evidence/reds.jsonl is absent"}
    if ledger.is_file():
        rows = []
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        states = Counter(str(row.get("state", "")) for row in rows)
        accepted = [row for row in rows if row.get("state") == "accepted"]
        expired = 0
        for row in accepted:
            try:
                expired += (
                    date.fromisoformat(str((row.get("accepted") or {}).get("expiry", "")))
                    < as_of_date
                )
            except ValueError:
                expired += 1
        open_count = states.get("open", 0)
        reds = {
            "open": open_count,
            "fixed": states.get("fixed", 0),
            "accepted_live": len(accepted) - expired,
            "accepted_expired": expired,
            "live_open": open_count + expired,
        }
    issues = inputs / "PREEXISTING-ISSUES.md"
    preexisting: dict[str, Any] = {
        "state": "not measured",
        "why": "PREEXISTING-ISSUES.md is absent",
    }
    if issues.is_file():
        statuses: Counter[str] = Counter()
        for line in issues.read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and cells[0].isdigit():
                statuses[cells[-1]] += 1
        open_statuses = ("READY", "RUNNING", "DECIDED")
        preexisting = {
            "rows": sum(statuses.values()),
            "status_counts": dict(sorted(statuses.items())),
            "ready_or_running": sum(
                c for s, c in statuses.items() if s.upper().startswith(open_statuses)
            ),
        }
    census_data = _json(root / "evidence" / "projection" / "census.json") or {}
    counts = census_data.get("counts", {}) if isinstance(census_data, dict) else {}
    census = {
        key: counts.get(key)
        for key in (
            "universe",
            "tool_modules",
            "page_tools",
            "orphans",
            "views",
            "unclassified",
            "view_share",
        )
    }
    cli_test = root / "scripts" / "tests" / "test_script_cli_imports.py"
    hit = EXPECTED_RE.search(cli_test.read_text(encoding="utf-8")) if cli_test.is_file() else None
    pins = _json(root / "scripts" / "reachable_pins.json") or {}
    baseline = _json(root / "evidence" / "context-budget-baseline.json") or {}
    return {
        "sizes": {
            "files_in_scope": len(files),
            "over_budget": int(over_budget),
            "over_ceiling": over_ceiling,
            "named_debt": named,
            "unrecorded_over_ceiling": unrecorded,
        },
        "reds": reds,
        "preexisting": preexisting,
        "census": census,
        "expected_scripts": int(hit.group(1)) if hit else None,
        "reachable": pins.get("pinned", {}) if isinstance(pins, dict) else {},
        "context_budget": {"pinned": int(baseline.get("pinned", 0))}
        if isinstance(baseline, dict)
        else {},
    }


def derive_docs(root: Path, as_of_date: date) -> dict[str, Any]:
    import check_doc_freshness  # pyrefly: ignore[missing-import] - a sibling script

    try:
        scope = check_doc_freshness.scan(root)
    except Exception as exc:  # Unmeasurable and a scan that cannot run are both "not measured"
        return {"state": "not measured", "why": str(exc)}
    dated = [drift for drift in scope.drift if drift.since is not None]
    expired = sorted(
        {
            drift.doc
            for drift in dated
            if (as_of_date - drift.since).days > check_doc_freshness.EXPIRY_DAYS
        }
    )
    return {
        "verified_pages": len(scope.pages),
        "unverified": len(scope.unverified),
        "stale": len(dated),
        "expired": len(expired),
        "expired_docs": expired[:5],
        "banner_pages": len(scope.banners),
        "undated_findings": sum(1 for drift in scope.drift if drift.since is None),
    }


def derive_worklogs(root: Path, landed: list[str]) -> dict[str, Any]:
    folder = root / "evidence" / "worklogs" / "lanes"
    if not folder.is_dir():
        return {"state": "not measured", "why": "evidence/worklogs/lanes is absent"}
    files = sorted(folder.glob("*.md"))
    with_log = with_section10 = 0
    durations: list[float] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        with_log += bool(re.search(r"^## LOG", text, re.MULTILINE))
        with_section10 += bool(re.search(r"^## 10[.\s]|§10", text, re.MULTILINE))
        stamps: list[datetime] = []
        for line in text.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (
                isinstance(row, dict)
                and row.get("stamp") == "observed"
                and isinstance(row.get("t"), str)
            ):
                try:
                    stamps.append(datetime.fromisoformat(row["t"]))
                except ValueError:
                    continue
        if len(stamps) >= 2:
            try:
                durations.append((max(stamps) - min(stamps)).total_seconds())
            except TypeError:
                continue
    observed: dict[str, Any] = {
        "state": "not measured",
        "why": "no worklog carries two observed LOG stamps",
    }
    if durations:
        observed = {
            "n": len(durations),
            "median_seconds": _r(statistics.median(durations), 1),
            "mean_seconds": _r(statistics.mean(durations), 1),
            "max_seconds": _r(max(durations), 1),
        }
    have = {path.stem for path in files}
    unique = list(dict.fromkeys(landed))
    recent = list(dict.fromkeys(reversed(unique)))[:20]
    covered = sum(1 for lane in unique if lane in have)
    recent_covered = sum(1 for lane in recent if lane in have)
    return {
        "files": len(files),
        "with_log": int(with_log),
        "with_section10": int(with_section10),
        "observed_wall": observed,
        "landed_unique": len(unique),
        "landed_with_worklog": covered,
        "landed_coverage": _r(covered / len(unique), 3) if unique else 0.0,
        "recent20_with_worklog": recent_covered,
        "recent20_coverage": _r(recent_covered / len(recent), 3) if recent else 0.0,
    }


def derive_conflicts(inputs: Path) -> dict[str, Any]:
    data = _json(inputs / "records" / "data" / "land-76-recon.json")
    if not isinstance(data, dict):
        return {"state": "not measured", "why": "records/data/land-76-recon.json is absent"}
    counts = data.get("counts_current_floor") or {}
    stats = counts.get("trial_stats") or {}
    lanes = int(stats.get("lanes", 0))
    events = int(counts.get("trial_events", 0))
    return {
        "floor": str(data.get("floor_tip_recheck", "")),
        "raw_clean": int(counts.get("raw_clean", 0)),
        "dropped_superseded": int(counts.get("dropped_superseded", 0)),
        "kept": int(counts.get("kept", 0)),
        "lanes": lanes,
        "lanes_conflicting": int(stats.get("lanes_conflicting", 0)),
        "events_total": events,
        "events_per_lane": _r(events / lanes, 1) if lanes else 0.0,
        "events": stats.get("events", {}),
        "top_files": stats.get("top_files", [])[:3],
    }


#: A backticked token that names a lane or brief: a kebab name ending in a number or passN.
LANE_TOKEN_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*-(?:[0-9]+|pass[0-9]+)$")
#: A backticked abbreviated commit sha (7-40 hex).
SHA_TOKEN_RE = re.compile(r"^[0-9a-f]{7,40}$")
BACKTICK_RE = re.compile(r"`([^`]+)`")
#: A fix cell that names landed work must say one of these; anything else is reported drift.
STATUS_WORDS = ("landed", "in review", "superseded")


def _landed_named(fix: str, subjects: list[str], root: Path, ref: str) -> list[str]:
    """The backticked lanes/shas in a fix cell whose work is an ancestor of `ref`.

    Read-only: the register is reported, never rewritten. A lane counts as landed when an ancestor
    commit's subject names it as a whole token (a merge subject or the lane's own worklog commit);
    a sha counts as landed when `git merge-base --is-ancestor` says so.
    """
    if any(word in fix.lower() for word in STATUS_WORDS):
        return []
    named: list[str] = []
    for token in BACKTICK_RE.findall(fix):
        token = token.strip()
        if LANE_TOKEN_RE.match(token):
            pattern = re.compile(rf"(?<![a-z0-9-]){re.escape(token)}(?![a-z0-9-])")
            if any(pattern.search(subject) for subject in subjects) and token not in named:
                named.append(token)
        elif SHA_TOKEN_RE.match(token) and token not in named:
            done = proc.run(
                ["git", "merge-base", "--is-ancestor", token, ref], cwd=root, timeout=60
            )
            if done.code == 0:
                named.append(token)
    return named


def derive_rot(inputs: Path, rules: dict[str, Any], root: Path, ref: str) -> dict[str, Any]:
    path = inputs / "SELF-IMPROVE.md"
    if not path.is_file():
        return {
            "state": "not measured",
            "why": "SELF-IMPROVE.md is absent",
            "self_improve_rows": [],
            "landed_drift": None,
            "landed_drift_rows": [],
        }
    mapping = rules.get("rot_metrics", {})
    subjects = _git(root, "log", "--format=%s", ref).splitlines()
    rows: list[dict[str, Any]] = []
    drift: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        fix = " ".join(cells[4].split())
        state = (
            "ready"
            if "READY" in fix
            else "in review"
            if "in review" in fix
            else "landed"
            if "landed" in fix
            else "tracked"
            if "tracks" in fix
            else "unstated"
        )
        named = _landed_named(fix, subjects, root, ref) if subjects else []
        rows.append(
            {
                "n": int(cells[0]),
                "fix_state": state,
                "fix": fix[:110],
                "measured_by": str(mapping.get(cells[0], "")),
                "how_we_know": " ".join(cells[5].split())[:110],
            }
        )
        if named:
            drift.append({"n": int(cells[0]), "named": named, "fix": fix[:110]})
    states = Counter(row["fix_state"] for row in rows)
    return {
        "read_from": "harness-local/agent-workflow/SELF-IMPROVE.md",
        "self_improve_rows": rows,
        "fix_states": dict(sorted(states.items())),
        "open_rows": sum(count for state, count in states.items() if state != "landed"),
        "landed_drift": len(drift),
        "landed_drift_rows": drift,
    }


def derive_hygiene(root: Path) -> dict[str, Any]:
    branches = [
        line for line in _git(root, "branch", "--format=%(refname:short)").splitlines() if line
    ]
    worktrees = [
        line
        for line in _git(root, "worktree", "list", "--porcelain").splitlines()
        if line.startswith("worktree ")
    ]
    return {
        "source": "live",
        "branches": len(branches),
        "lane_branches": sum(1 for name in branches if name.startswith("lane/")),
        "worktrees": len(worktrees),
        "free_disk_gb": _r(shutil.disk_usage(root).free / 1e9, 1),
    }
