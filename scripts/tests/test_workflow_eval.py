"""The process eval instrument: synthetic fixtures prove every derivation, refusal and drift.

`scripts/workflow_eval.py` derives the machine's scorecard from real artefacts (reviews, git
landings/receipts, tip stamps, suite receipt, census, reds, worklogs, SELF-IMPROVE rows) and never
invents a number. These tests build a throwaway checkout whose review verdicts, git merge/receipt
history, tip stamps and worklog LOG blocks are known by construction, so each derivation is pinned
to its formula: the blocker rate is blocked reviews over all reviews (not blockers over reviews),
first-try suite rate counts batches with no `fix(...)` commit before their receipt, the waiting
queue drops a clean tip that is a proper ancestor of another clean tip, the oldest waiting age is
`as_of` minus the reviewed sha's commit date, worklog wall seconds read only `observed` stamps,
and a threshold breach is data (`scripts/workflow_eval_rules.json`), never prose.

The three exits are pinned by the CLI's own codes: 0 written/checked, 1 drift, 2 NOT MEASURED (no
reviews tree, no committed snapshot, no rules).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "workflow_eval.py"
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.home import shared_checkout  # noqa: E402  # pyrefly: ignore[missing-import]

AS_OF = "2026-12-18T12:00:00Z"
NEXT_DAY = "2026-12-19T12:00:00Z"
REF = "origin/land/final5"


def _git(root: Path, *args: str, when: str | None = None) -> str:
    env = os.environ.copy()
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
    done = proc.run(["git", *args], cwd=root, env=env, timeout=60)
    assert done.code == 0, f"git {args}: {done.stderr}"
    return done.stdout.strip()


def _write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _commit(root: Path, message: str, when: str, files: dict[str, str] | None = None) -> str:
    if files:
        _write(root, files)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message, when=when)
    return _git(root, "rev-parse", "HEAD")


def _review(lane: str, sha: str, verdict: str, blockers: int = 0, gap: bool = False) -> str:
    data: dict[str, Any] = {
        "lane": f"lane/{lane}",
        "sha": sha[:9],
        "verdict": verdict,
        "blockers": [{"claim": f"claim {n}", "command": "cmd", "exit": 1} for n in range(blockers)],
        "followups": [],
        "could_not_check": ["gap"] if gap else [],
    }
    return json.dumps(data)


STAMPS = {
    "wall": {
        "alpha-wall": {"inputs": "aa", "seconds": 10.0, "sha": "0000000", "state": "green"},
        "beta-wall": {"inputs": "bb", "seconds": 30.0, "sha": "0000000", "state": "green"},
    }
}
SUITE = {
    "digest": "d1",
    "sha": "0000000",
    "passed": 16,
    "failed": 0,
    "skipped": 1,
    "seconds": 21.0,
    "workers": "auto",
    "junit": "j.xml",
    "when": "2026-12-17T00:00:00Z",
}
CENSUS = {
    "counts": {
        "universe": 5,
        "tool_modules": 1,
        "page_tools": 1,
        "orphans": 4,
        "views": 2,
        "unclassified": 0,
        "view_share": 0.4,
    },
    "wall_inputs": {"sabotage": [], "universe_in_any": []},
}
RECON = {
    "generated_at": "2026-12-18T00:00:00Z",
    "floor_tip_recheck": "08386e4eb",
    "counts_current_floor": {
        "raw_clean": 3,
        "dropped_superseded": 1,
        "kept": 2,
        "trial_events": 10,
        "trial_stats": {
            "lanes": 2,
            "lanes_conflicting": 1,
            "events": {"derived": 6, "docs_hand": 1, "additive_union": 2, "code": 1},
            "unique_files": {"derived": 3, "docs_hand": 1, "additive_union": 2, "code": 1},
            "top_files": [["STATE.md", 2], ["evidence/projection/census.json", 1]],
        },
    },
    "merge_order": [],
}
REDS = "\n".join(
    [
        "# header comment",
        json.dumps({"id": 1, "state": "open", "source": "red", "test": "t1"}),
        json.dumps({"id": 2, "state": "fixed", "source": "red", "test": "t2"}),
        json.dumps(
            {
                "id": 3,
                "state": "accepted",
                "source": "review",
                "accepted": {"expiry": "2099-01-01", "reason": "r"},
            }
        ),
        json.dumps(
            {
                "id": 4,
                "state": "accepted",
                "source": "review",
                "accepted": {"expiry": "2026-12-01", "reason": "r"},
            }
        ),
    ]
)
PREEXISTING = """# PREEXISTING

| # | issue | source | owner | action | status |
|---:|---|---|---|---|---|
| 1 | one | src | own | lane | READY |
| 2 | two | src | own | none | recorded |
"""
SELF_IMPROVE = """# SELF-IMPROVE

| # | evidence | problem shape (reframe term) | the rot | fix (brief / landed) | how we know |
|---:|---|---|---|---|---|
| 1 | e1 | shape one | rot one | `fix-one` (READY) | know one |
| 2 | e2 | shape two | rot two | landed in land-75 | know two |
"""
RULES = {
    "schema": 1,
    "thresholds": [
        {
            "metric": "reviews.blocker_rate",
            "direction": "max",
            "limit": 0.2,
            "why": "w1",
            "brief": "brief-one",
        },
        {
            "metric": "debt.reds.live_open",
            "direction": "max",
            "limit": 0,
            "why": "w2",
            "brief": "brief-two",
        },
        {
            "metric": "landing.first_try_rate",
            "direction": "min",
            "limit": 0.5,
            "why": "w3",
            "brief": "brief-three",
        },
        {
            "metric": "hygiene.worktrees",
            "direction": "max",
            "limit": 50,
            "why": "w4",
            "brief": "brief-four",
        },
    ],
    "rot_metrics": {"1": "wall_cost.seconds_total", "2": ""},
}

LOG_TWO = """# alpha — work log

## LOG

```jsonl
{"t":"2026-12-14T10:00:00+00:00","stamp":"observed","cmd":"start","exit":0}
{"t":"2026-12-14T10:30:00+00:00","stamp":"observed","cmd":"end","exit":0}
```

## 10. Tools I did not use

none
"""
LOG_NONE = """# delta — work log

## LOG

```jsonl
{"t": null, "stamp": "none", "cmd": "read", "exit": 0, "why": "read"}
{"t": "~10:30", "stamp": "derived", "cmd": "commit", "exit": 0, "why": "between anchors"}
```
"""


def _tree(tmp_path: Path) -> dict[str, Any]:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "test")
    _git(root, "config", "user.email", "test@example.com")
    local = "harness-local/agent-workflow"
    _write(
        root,
        {
            "docs/guide.md": (
                "---\ngoverns: scripts\nverified: 2026-12-01\n---\n\n# Guide\n\nBody.\n"
            ),
            "scripts/foo.py": "x = 1\n",
            "scripts/tip_stamps.json": json.dumps(STAMPS),
            "scripts/size_budgets.json": "{}",
            "scripts/reachable_pins.json": json.dumps(
                {"pinned": {"live": 5, "manual": 2, "one-shot": 0, "orphan": 0}}
            ),
            "scripts/tests/test_script_cli_imports.py": "EXPECTED = 11\n",
            "evidence/suite_green.json": json.dumps(SUITE),
            "evidence/projection/census.json": json.dumps(CENSUS),
            "evidence/context-budget-baseline.json": json.dumps(
                {"pinned": 2, "violations": {"T1": {"number": 4096}}}
            ),
            "evidence/reds.jsonl": REDS,
            f"{local}/records/data/land-76-recon.json": json.dumps(RECON),
            f"{local}/PREEXISTING-ISSUES.md": PREEXISTING,
            f"{local}/SELF-IMPROVE.md": SELF_IMPROVE,
        },
    )
    base = _commit(root, "chore(base): fixture root", "2026-12-01T10:00:00+00:00")
    _git(root, "branch", "-M", "main")

    def lane(name: str, when: str, parent: str = "main") -> str:
        _git(root, "checkout", "-q", "-b", f"lane/{name}", parent)
        sha = _commit(root, f"feat({name}): work", when, {f"scripts/{name}.py": f"x = '{name}'\n"})
        _git(root, "checkout", "-q", "main")
        return sha

    a1 = lane("alpha", "2026-12-10T10:00:00+00:00")
    b1 = lane("beta", "2026-12-11T10:00:00+00:00")
    _git(root, "checkout", "-q", "-b", "lane/beta-pass2", "lane/beta")
    b2 = _commit(
        root, "feat(beta): pass2", "2026-12-12T10:00:00+00:00", {"scripts/beta.py": "x = 'b2'\n"}
    )
    _git(root, "checkout", "-q", "main")
    g1 = lane("gamma", "2026-12-13T10:00:00+00:00")
    z1 = lane("zeta", "2026-12-13T11:00:00+00:00")
    e1 = lane("epsilon", "2026-12-13T12:00:00+00:00")
    d1 = lane("delta", "2026-12-15T09:00:00+00:00")
    t1 = lane("eta", "2026-12-16T09:00:00+00:00")

    _git(
        root,
        "merge",
        "-q",
        "--no-ff",
        "lane/alpha",
        "-m",
        "Merge lane/alpha (aaaaaaa): alpha work",
        when="2026-12-14T10:00:00+00:00",
    )
    _commit(
        root,
        "chore(receipt): land-suite green at this tree — 12 passed, 1 skipped, 0 failed, 25.5 s",
        "2026-12-14T11:00:00+00:00",
        {"scripts/foo.py": "x = 2\n"},
    )
    _commit(
        root,
        "fix(pins): re-pin after receipt",
        "2026-12-15T08:00:00+00:00",
        {"scripts/foo.py": "x = 3\n"},
    )
    _git(
        root,
        "merge",
        "-q",
        "--no-ff",
        "lane/delta",
        "-m",
        "Merge lane/delta (ddddddd): delta work",
        when="2026-12-15T10:00:00+00:00",
    )
    _commit(
        root,
        "chore(receipt): land-suite green at this tree — 14 passed, 0 skipped, 0 failed, 30.0 s",
        "2026-12-15T12:00:00+00:00",
        {"scripts/foo.py": "x = 4\n"},
    )
    _git(
        root,
        "merge",
        "-q",
        "--no-ff",
        "lane/eta",
        "-m",
        "Merge branch 'lane/eta' into lane/land-75",
        when="2026-12-16T10:00:00+00:00",
    )
    _commit(
        root,
        "chore(walls): re-read all four walls at the merged tip",
        "2026-12-16T11:00:00+00:00",
        {"scripts/foo.py": "x = 5\n"},
    )
    tip = _commit(
        root,
        "chore(receipt): land-suite green at this tree — 16 passed, 0 skipped, 0 failed, 21.0 s",
        "2026-12-16T12:00:00+00:00",
        {"scripts/foo.py": "x = 6\n"},
    )
    _git(root, "update-ref", f"refs/remotes/{REF}", tip)

    reviews = {
        "alpha.json": _review("alpha", a1, "trustworthy"),
        "beta.json": _review("beta", b1, "trustworthy with the stated gap", gap=True),
        "beta-pass2.json": _review("beta-pass2", b2, "trustworthy with the stated gap", gap=True),
        "gamma.json": _review("gamma", g1, "trustworthy", blockers=1),
        "zeta.json": _review("zeta", z1, "not yet worth reading", blockers=2),
        "epsilon.json": _review("epsilon", e1, "not yet worth reading"),
        "delta.json": _review("delta", d1, "trustworthy"),
    }
    _write(root, {f"{local}/reviews/{name}": text for name, text in reviews.items()})
    _write(
        root,
        {
            "evidence/worklogs/lanes/alpha.md": LOG_TWO,
            "evidence/worklogs/lanes/delta.md": LOG_NONE,
            "evidence/worklogs/lanes/other.md": LOG_NONE,
        },
    )
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps(RULES), encoding="utf-8")
    return {
        "root": root,
        "records": tmp_path / "records",
        "rules": rules,
        "base": base,
        "a1": a1,
        "b1": b1,
        "b2": b2,
        "g1": g1,
        "z1": z1,
        "e1": e1,
        "d1": d1,
        "t1": t1,
        "tip": tip,
    }


def _run(*argv: str) -> proc.Ran:
    return proc.run([sys.executable, str(SCRIPT), *argv], cwd=ROOT, timeout=120)


def _cli(tree: dict[str, Any], mode: str, *extra: str, now: str | None = None) -> proc.Ran:
    args = [
        mode,
        "--root",
        str(tree["root"]),
        "--records",
        str(tree["records"]),
        "--rules",
        str(tree["rules"]),
        "--ref",
        REF,
    ]
    if now:
        args += ["--now", now]
    return _run(*args, *extra)


def _written(tree: dict[str, Any], now: str = AS_OF) -> dict[str, Any]:
    done = _cli(tree, "--write", now=now)
    assert done.code == 0, done.stderr + done.stdout
    return json.loads((tree["records"] / "latest.json").read_text(encoding="utf-8"))


def test_review_derivations_count_lanes_and_cycles(tmp_path: Path) -> None:
    doc = _written(_tree(tmp_path))
    metrics = doc["metrics"]
    assert doc["as_of_date"] == "2026-12-18"
    assert metrics["reviews"]["total"] == 7
    assert metrics["reviews"]["blocked"] == 2
    assert metrics["reviews"]["blocker_rate"] == round(2 / 7, 4)
    assert metrics["reviews"]["blockers_total"] == 3
    assert metrics["reviews"]["blockers_mean"] == 1.5
    assert metrics["reviews"]["rereview_families"] == 1
    assert metrics["reviews"]["family_count"] == 6
    assert metrics["reviews"]["rereview_rate"] == round(1 / 6, 4)
    assert metrics["lanes"]["waiting_clean_raw"] == 2
    assert metrics["lanes"]["waiting_clean_kept"] == 1
    assert metrics["lanes"]["superseded_waiting"] == 1
    assert metrics["lanes"]["awaiting_rereview"] == 3
    assert metrics["lanes"]["oldest_waiting_lane"] == "beta-pass2"
    assert metrics["lanes"]["oldest_waiting_days"] == round(6 + 2 / 24, 2)
    assert metrics["lanes"]["landed_git"] == 3
    assert metrics["lanes"]["landings_git"] == 3
    assert metrics["lanes"]["reviews_on_landed_tips"] == 2


def test_landing_batches_first_try_and_escapes(tmp_path: Path) -> None:
    metrics = _written(_tree(tmp_path))["metrics"]
    landing = metrics["landing"]
    assert landing["batches_measured"] == 2
    assert landing["landings_measured"] == 2
    assert landing["batch_sizes"] == [1, 1]
    assert landing["first_try_batches"] == 1
    assert landing["first_try_rate"] == 0.5
    assert landing["rerun_receipts"] == 0
    assert metrics["escapes"]["post_receipt_fixes"] == 1
    assert metrics["escapes"]["per_landed_lane"] == 0.5
    assert metrics["escapes"]["samples"] == ["fix(pins): re-pin after receipt"]
    walls = metrics["wall_cost"]
    assert walls["seconds_total"] == 40.0
    assert walls["seconds_mean"] == 20.0
    assert walls["refreshes_measured"] == 1
    assert walls["refreshes_per_landing"] == 0.5


def test_debt_docs_worklogs_conflicts_and_rot(tmp_path: Path) -> None:
    doc = _written(_tree(tmp_path))
    metrics = doc["metrics"]
    assert metrics["debt"]["reds"] == {
        "open": 1,
        "fixed": 1,
        "accepted_live": 1,
        "accepted_expired": 1,
        "live_open": 2,
    }
    assert metrics["debt"]["preexisting"]["rows"] == 2
    assert metrics["debt"]["preexisting"]["status_counts"] == {"READY": 1, "recorded": 1}
    assert metrics["debt"]["census"] == {
        "universe": 5,
        "tool_modules": 1,
        "page_tools": 1,
        "orphans": 4,
        "views": 2,
        "unclassified": 0,
        "view_share": 0.4,
    }
    assert metrics["debt"]["expected_scripts"] == 11
    assert metrics["debt"]["reachable"] == {"live": 5, "manual": 2, "one-shot": 0, "orphan": 0}
    assert metrics["debt"]["context_budget"] == {"pinned": 2}
    docs = metrics["docs"]
    assert docs["verified_pages"] == 1
    assert docs["expired"] == 0
    assert docs["stale"] == 1
    work = metrics["worklogs"]
    assert work["files"] == 3
    assert work["with_log"] == 3
    assert work["with_section10"] == 1
    assert work["observed_wall"] == {
        "n": 1,
        "median_seconds": 1800.0,
        "mean_seconds": 1800.0,
        "max_seconds": 1800.0,
    }
    assert work["landed_unique"] == 3
    assert work["landed_with_worklog"] == 2
    conflicts = metrics["conflicts"]
    assert conflicts["kept"] == 2
    assert conflicts["lanes_conflicting"] == 1
    assert conflicts["events_total"] == 10
    rot = doc["rot"]
    rows = {row["n"]: row for row in rot["self_improve_rows"]}
    assert rows[1]["fix_state"] == "ready"
    assert rows[1]["measured_by"] == "wall_cost.seconds_total"
    assert rows[2]["fix_state"] == "landed"
    assert rows[2]["measured_by"] == ""
    assert rot["fix_states"] == {"landed": 1, "ready": 1}
    assert rot["open_rows"] == 1


def test_thresholds_are_data_and_breaches_become_top_risks(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    doc = _written(tree)
    alerts = {row["metric"]: row for row in doc["alerts"]}
    assert alerts["reviews.blocker_rate"]["state"] == "breach"
    assert alerts["debt.reds.live_open"]["state"] == "breach"
    # A zero-limit target is capped at ratio 1.0 (policy: any positive count breaches, but the
    # ratio may not mask a proportional breach such as blocker_rate 1.429).
    assert alerts["debt.reds.live_open"]["ratio"] == 1.0
    assert alerts["landing.first_try_rate"]["state"] == "near"
    assert alerts["hygiene.worktrees"]["state"] == "ok"
    page = (tree["records"] / "latest.md").read_text(encoding="utf-8")
    assert "brief-two" in page and "brief-one" in page
    assert page.index("brief-one") < page.index("brief-two")


def test_write_check_is_idempotent_and_detects_drift(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    _written(tree)
    for _ in range(2):
        done = _cli(tree, "--check")
        assert done.code == 0, done.stdout + done.stderr
    assert (tree["records"] / "snapshots" / "2026-12-18T120000Z.json").exists()
    review = tree["root"] / "harness-local/agent-workflow/reviews/gamma.json"
    original = review.read_text(encoding="utf-8")
    review.write_text(_review("gamma", tree["g1"], "trustworthy"), encoding="utf-8")
    done = _cli(tree, "--check")
    assert done.code == 1
    assert "reviews.blocker_rate" in done.stderr
    review.write_text(original, encoding="utf-8")
    page = tree["records"] / "latest.md"
    page.write_text(page.read_text(encoding="utf-8") + "\nstray\n", encoding="utf-8")
    done = _cli(tree, "--check")
    assert done.code == 1
    assert "latest.md" in done.stderr


def test_delta_names_what_moved_and_first_snapshot_says_so(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    _written(tree)
    first = _cli(tree, "--delta")
    assert first.code == 0
    assert "first snapshot" in first.stdout
    extra = tree["root"] / "harness-local/agent-workflow/reviews/alpha-pass2.json"
    extra.write_text(_review("alpha-pass2", tree["a1"], "trustworthy"), encoding="utf-8")
    # Same UTC day: a timestamped second snapshot must survive and --delta must see the first.
    _assert_written = _cli(tree, "--write", now="2026-12-18T12:30:00Z")
    assert _assert_written.code == 0, _assert_written.stderr
    snapshots = sorted(p.name for p in (tree["records"] / "snapshots").glob("*.json"))
    assert snapshots == ["2026-12-18T120000Z.json", "2026-12-18T123000Z.json"]
    delta = _cli(tree, "--delta")
    assert delta.code == 0
    assert "first snapshot" not in delta.stdout
    assert "reviews.total: 7 -> 8" in delta.stdout
    assert "lanes" in delta.stdout


def test_exits_two_when_a_source_or_the_snapshot_is_missing(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    assert _cli(tree, "--check").code == 2
    assert _cli(tree, "--write", now=AS_OF).code == 0
    shutil.rmtree(tree["root"] / "harness-local/agent-workflow/reviews")
    done = _cli(tree, "--write", now=AS_OF)
    assert done.code == 2
    assert "NOT MEASURED" in done.stderr


def test_an_expired_doc_is_measured_at_as_of(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    doc = _written(tree, now="2027-01-05T12:00:00Z")
    assert doc["metrics"]["docs"]["expired"] == 1
    assert doc["metrics"]["docs"]["expired_docs"] == ["docs/guide.md"]


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _lookup(metrics: dict[str, Any], dotted: str) -> Any:
    node: Any = metrics
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def test_shared_inputs_ignore_a_worktree_local_copy(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    worktree = tmp_path / "wt"
    _git(tree["root"], "worktree", "add", "--detach", str(worktree))
    stale = worktree / "harness-local/agent-workflow"
    reviews = stale / "reviews"
    reviews.mkdir(parents=True)
    stale_review = _review("alpha", tree["a1"], "trustworthy")
    (reviews / "only.json").write_text(stale_review, encoding="utf-8")
    (stale / "SELF-IMPROVE.md").write_text(SELF_IMPROVE.split("| 2 |")[0] + "\n", encoding="utf-8")
    done = _run(
        "--write",
        "--root",
        str(worktree),
        "--records",
        str(tree["records"]),
        "--rules",
        str(tree["rules"]),
        "--ref",
        REF,
        "--now",
        AS_OF,
    )
    assert done.code == 0, done.stderr + done.stdout
    doc = json.loads((tree["records"] / "latest.json").read_text(encoding="utf-8"))
    assert doc["metrics"]["reviews"]["total"] == 7
    assert len(doc["rot"]["self_improve_rows"]) == 2
    assert (
        Path(doc["sources"]["inputs"]["agent_workflow"]).resolve()
        == (tree["root"] / "harness-local/agent-workflow").resolve()
    )
    refused = _run(
        "--write",
        "--root",
        str(worktree),
        "--inputs",
        str(stale),
        "--records",
        str(tree["records"]),
        "--rules",
        str(tree["rules"]),
        "--ref",
        REF,
        "--now",
        AS_OF,
    )
    assert refused.code == 2
    assert "worktree-local copy" in refused.stderr


def test_informational_zero_limit_thresholds_never_hold_the_top_risk(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    data = json.loads(tree["rules"].read_text(encoding="utf-8"))
    for row in data["thresholds"]:
        if row["metric"] == "hygiene.worktrees":
            row.update({"limit": 0, "informational": True})
    tree["rules"].write_text(json.dumps(data), encoding="utf-8")
    doc = _written(tree)
    alerts = {row["metric"]: row for row in doc["alerts"]}
    assert alerts["hygiene.worktrees"]["state"] == "breach"
    assert alerts["hygiene.worktrees"]["ratio"] == 1.0
    assert alerts["hygiene.worktrees"]["informational"] is True
    page = (tree["records"] / "latest.md").read_text(encoding="utf-8")
    assert "brief-four" not in page
    assert "brief-one" in page


def test_every_why_names_the_shipped_snapshot_floor() -> None:
    snapshot_path = (
        shared_checkout(ROOT)
        / "harness-local"
        / "agent-workflow"
        / "records"
        / "workflow-eval"
        / "latest.json"
    )
    if not snapshot_path.is_file():
        pytest.skip(f"no shared workflow-eval snapshot on this machine ({snapshot_path})")
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    rules = json.loads((ROOT / "scripts" / "workflow_eval_rules.json").read_text("utf-8"))
    metrics = snapshot.get("metrics", {})
    problems: list[str] = []
    for row in rules.get("thresholds", []):
        metric = str(row.get("metric", ""))
        refs = row.get("floor_metrics")
        if not isinstance(refs, list) or not refs:
            problems.append(f"{metric}: no floor_metrics list to check its why against")
            continue
        values: list[float] = []
        for ref in refs:
            value = _lookup(metrics, str(ref))
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                problems.append(
                    f"{metric}: floor_metrics names {ref!r} but the snapshot has no number"
                )
            else:
                values.append(float(value))
        why = _ISO_DATE.sub("", str(row.get("why", "")))
        for token in _NUMBER.findall(why):
            digits = len(token.split(".")[1]) if "." in token else 0
            if not any(round(value, digits) == float(token) for value in values):
                problems.append(
                    f"{metric}: why names {token} but the shipped snapshot has "
                    + ", ".join(f"{ref}={_lookup(metrics, str(ref))}" for ref in refs)
                )
    assert not problems, "\n".join(problems)
