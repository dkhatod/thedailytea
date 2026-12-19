"""The process eval instrument: synthetic fixtures prove every derivation, refusal and drift.

`scripts/workflow_eval.py` derives the machine's scorecard from real artefacts (reviews, git
landings/receipts, tip stamps, suite receipt, census, reds, worklogs, SELF-IMPROVE rows) and never
invents a number. The throwaway checkout lives in `workflow_eval_fixtures.py`; these tests pin the
formulas: blocker rate is blocked reviews over all reviews, first-try suite rate counts batches with
no `fix(...)` commit before their receipt, the waiting queue drops a clean tip that is a proper
ancestor of another clean tip, the oldest waiting age is `as_of` minus the reviewed sha's commit
date, worklog wall seconds read only `observed` stamps, and a threshold breach is data
(`scripts/workflow_eval_rules.json`), never prose.

The three exits are pinned by the CLI's own codes: 0 written/checked, 1 drift, 2 NOT MEASURED (no
reviews tree, no committed snapshot, no rules).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import workflow_eval_evidence  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.home import shared_checkout  # noqa: E402  # pyrefly: ignore[missing-import]
from workflow_eval_fixtures import (  # noqa: E402  # pyrefly: ignore[missing-import]
    AS_OF,
    REF,
    SELF_IMPROVE,
    _age,
    _cli,
    _commit,
    _git,
    _review,
    _run,
    _tree,
    _written,
)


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
    _age(review)
    done = _cli(tree, "--check")
    assert done.code == 1
    assert "reviews.blocker_rate" in done.stderr
    review.write_text(original, encoding="utf-8")
    _age(review)
    page = tree["records"] / "latest.md"
    page.write_text(page.read_text(encoding="utf-8") + "\nstray\n", encoding="utf-8")
    done = _cli(tree, "--check")
    assert done.code == 1
    assert "latest.md" in done.stderr


def test_check_refuses_a_snapshot_behind_the_floor_unless_allowed(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    doc = _written(tree)
    old = doc["tip"]
    _commit(
        tree["root"],
        "chore(note): floor moved after the snapshot",
        "2026-12-16T13:00:00+00:00",
        {"scripts/foo.py": "x = 7\n"},
    )
    new = _git(tree["root"], "rev-parse", "HEAD")
    _git(tree["root"], "update-ref", f"refs/remotes/{REF}", new)
    refused = _cli(tree, "--check")
    assert refused.code == 1
    assert f"snapshot at {old[:9]}, floor {new[:9]} — run workflow_eval" in refused.stderr
    allowed = _cli(tree, "--check", "--allow-behind")
    assert allowed.code == 1
    assert "snapshot at" not in allowed.stderr
    assert "DRIFT" in allowed.stderr


def test_check_refuses_a_differing_non_ancestor_tip_as_stale(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    old = _written(tree)["tip"]
    _git(tree["root"], "checkout", "-q", "--orphan", "elsewhere")
    new = _commit(
        tree["root"],
        "chore(other): an unrelated floor history",
        "2026-12-16T13:00:00+00:00",
        {"scripts/bar.py": "y = 1\n"},
    )
    unrelated = proc.run(
        ["git", "merge-base", "--is-ancestor", old, new], cwd=tree["root"], timeout=60
    )
    assert unrelated.code == 1
    _git(tree["root"], "update-ref", f"refs/remotes/{REF}", new)
    refused = _cli(tree, "--check")
    assert refused.code == 1
    assert f"STALE — snapshot at {old[:9]}, floor {new[:9]} — run workflow_eval" in refused.stderr
    assert "DRIFT" not in refused.stderr


def test_self_improve_rows_naming_landed_work_without_a_status_are_reported(
    tmp_path: Path,
) -> None:
    tree = _tree(tmp_path)
    _git(tree["root"], "checkout", "-q", "-b", "lane/omega-1", "main")
    _commit(
        tree["root"],
        "feat(omega-1): work",
        "2026-12-16T13:00:00+00:00",
        {"scripts/omega.py": "x = 1\n"},
    )
    _git(tree["root"], "checkout", "-q", "main")
    _git(
        tree["root"],
        "merge",
        "-q",
        "--no-ff",
        "lane/omega-1",
        "-m",
        "Merge branch 'lane/omega-1' into main",
        when="2026-12-16T14:00:00+00:00",
    )
    _git(tree["root"], "update-ref", f"refs/remotes/{REF}", "HEAD")
    for review in (tree["root"] / "harness-local/agent-workflow/reviews").glob("*.json"):
        _age(review)
    a1 = tree["a1"][:9]
    b1 = tree["b1"][:9]
    rows = [
        "| 1 | e1 | shape one | rot one | `fix-one` (READY) | know one |",
        f"| 2 | e2 | shape two | rot two | landed in land-75 (`{a1}`) | know two |",
        f"| 3 | e3 | shape three | rot three | `{a1}` (READY) | know three |",
        f"| 4 | e4 | shape four | rot four | `{b1}` (READY) | know four |",
        "| 5 | e5 | shape five | rot five | `omega-1` (READY) | know five |",
        f"| 6 | e6 | shape six | rot six | `omega-1` landed; `{b1}` pending | know six |",
    ]
    path = tree["root"] / "harness-local/agent-workflow/SELF-IMPROVE.md"
    path.write_text(
        "# SELF-IMPROVE\n\n"
        "| # | evidence | problem shape (reframe term) | the rot | fix (brief / landed) "
        "| how we know |\n"
        "|---:|---|---|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )
    doc = _written(tree)
    rot = doc["rot"]
    assert rot["landed_drift"] == 2
    assert [row["n"] for row in rot["landed_drift_rows"]] == [3, 5]
    assert {row["n"]: row["named"] for row in rot["landed_drift_rows"]} == {
        3: [a1],
        5: ["omega-1"],
    }
    assert "`omega-1` (READY)" in path.read_text(encoding="utf-8")
    assert doc["metrics"]["register"]["landed_drift"] == 2
    check = _cli(tree, "--check")
    assert check.code == 0, check.stderr
    assert "row 3" in check.stdout and "row 5" in check.stdout


def test_landed_row_matches_a_land77_merge_subject_and_whole_token_status(
    tmp_path: Path,
) -> None:
    tree = _tree(tmp_path)
    for lane in ("omega-1", "landed-systemic-1"):
        _git(tree["root"], "checkout", "-q", "-b", f"lane/{lane}", "main")
        _commit(
            tree["root"],
            f"docs(lane): worklog and STATE for {lane}",
            "2026-12-16T13:00:00+00:00",
            {f"scripts/{lane}.py": "x = 1\n"},
        )
        _git(tree["root"], "checkout", "-q", "main")
        tip = _git(tree["root"], "rev-parse", f"lane/{lane}")
        _git(
            tree["root"],
            "merge",
            "-q",
            "--no-ff",
            f"lane/{lane}",
            "-m",
            f"Merge commit '{tip}' into land/77",
            when="2026-12-16T14:00:00+00:00",
        )
    _git(tree["root"], "update-ref", f"refs/remotes/{REF}", "HEAD")
    for review in (tree["root"] / "harness-local/agent-workflow/reviews").glob("*.json"):
        _age(review)
    rows = [
        "| 1 | e1 | shape one | rot one | `omega-1` (READY) | know one |",
        "| 2 | e2 | shape two | rot two | `landed-systemic-1` tracks the fix | know two |",
        "| 3 | e3 | shape three | rot three | landed in land-77 (`omega-1`) | know three |",
    ]
    path = tree["root"] / "harness-local/agent-workflow/SELF-IMPROVE.md"
    path.write_text(
        "# SELF-IMPROVE\n\n"
        "| # | evidence | problem shape (reframe term) | the rot | fix (brief / landed) "
        "| how we know |\n"
        "|---:|---|---|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )
    rot = _written(tree)["rot"]
    assert rot["landed_drift"] == 2
    assert [row["n"] for row in rot["landed_drift_rows"]] == [1, 2]
    assert {row["n"]: row["named"] for row in rot["landed_drift_rows"]} == {
        1: ["omega-1"],
        2: ["landed-systemic-1"],
    }
    states = {row["n"]: row["fix_state"] for row in rot["self_improve_rows"]}
    assert states == {1: "ready", 2: "tracked", 3: "landed"}


def test_superseded_ledger_drops_only_git_verified_review_claims(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    ledger = tree["root"] / "evidence/workflow/superseded_lanes.json"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(
        json.dumps(
            {
                "schema": 1,
                "superseded": [
                    {"lane": "gamma", "by": "alpha", "evidence": "alpha merge is an ancestor"},
                    {"lane": "epsilon", "by": "beta-pass2", "evidence": "not merged yet"},
                    {"lane": "zeta", "by": "no-such-lane", "evidence": "unverifiable"},
                ],
            }
        ),
        encoding="utf-8",
    )
    doc = _written(tree)
    lanes = doc["metrics"]["lanes"]
    assert lanes["awaiting_rereview"] == 2
    assert lanes["awaiting_superseded"] == 1
    assert lanes["awaiting_superseded_lanes"] == ["gamma"]
    assert lanes["awaiting_unverified_claims"] == ["epsilon", "zeta"]
    page = (tree["records"] / "latest.md").read_text(encoding="utf-8")
    assert "superseded_lanes.json" in page


def test_delta_names_what_moved_and_first_snapshot_says_so(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    _written(tree)
    first = _cli(tree, "--delta")
    assert first.code == 0
    assert "first snapshot" in first.stdout
    extra = tree["root"] / "harness-local/agent-workflow/reviews/alpha-pass2.json"
    extra.write_text(_review("alpha-pass2", tree["a1"], "trustworthy"), encoding="utf-8")
    _age(extra)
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


def test_a_linked_worktree_claiming_itself_shared_is_refused(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    worktree = tmp_path / "wt-self-shared"
    _git(tree["root"], "worktree", "add", "--detach", str(worktree))
    local = worktree / "harness-local" / "agent-workflow" / "reviews"
    local.mkdir(parents=True)
    review = local / "only.json"
    review.write_text(_review("alpha", tree["a1"], "trustworthy"), encoding="utf-8")
    _age(review)
    lake = worktree / ".cache" / "tdt-visibility" / "visibility.duckdb"
    lake.parent.mkdir(parents=True)
    lake.write_text("", encoding="utf-8")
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
    assert done.code == 2, done.stdout + done.stderr
    assert "shared checkout resolved to this linked worktree" in done.stderr
    assert "tea-shared-checkout" in done.stderr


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


FLOOR_SNAPSHOT = ROOT / "scripts" / "workflow_eval_floor_snapshot.json"


def _floor_metrics() -> dict[str, Any]:
    doc = json.loads(FLOOR_SNAPSHOT.read_text(encoding="utf-8"))
    return doc.get("metrics", {})


def test_every_why_names_the_shipped_snapshot_floor() -> None:
    rules = json.loads((ROOT / "scripts" / "workflow_eval_rules.json").read_text("utf-8"))
    metrics = _floor_metrics()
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


def _metric_paths(node: dict[str, Any], prefix: str = "") -> list[str]:
    paths: list[str] = []
    for key, value in node.items():
        dotted = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            paths.extend(_metric_paths(value, dotted))
        else:
            paths.append(dotted)
    return paths


def test_shipped_supersession_ledger_rows_are_git_proven() -> None:
    ledger = json.loads((ROOT / "evidence/workflow/superseded_lanes.json").read_text("utf-8"))
    floor = str(ledger.get("measured_at", ""))
    present = proc.run(
        ["git", "rev-parse", "--verify", f"{floor}^{{commit}}"], cwd=ROOT, timeout=60
    )
    if present.code != 0:
        pytest.skip(f"ledger floor {floor} is not in this clone")
    inputs = shared_checkout(ROOT) / "harness-local" / "agent-workflow"
    rows = {str(row.get("lane", "")).removeprefix("lane/"): row for row in ledger["superseded"]}
    assert rows["base-reds-fix-pass2"].get("by") == "base-reds-fix-redo-1"
    assert rows["base-reds-fix-redo-1-pass2"].get("by") == "docs-art-direction-recuth-1"
    assert "base-reds-fix" not in rows
    missing = [lane for lane, row in rows.items() if not str(row.get("by_sha", "")).strip()]
    assert not missing, f"ledger rows without a recorded by_sha: {missing}"
    unproven = [
        f"{lane} -> {row.get('by')} @ {row.get('by_sha')}"
        for lane, row in rows.items()
        if not workflow_eval_evidence._replacement_merge(
            ROOT,
            inputs,
            str(row.get("by", "")).removeprefix("lane/"),
            floor,
            str(row.get("by_sha", "")).strip(),
        )
    ]
    assert not unproven, unproven


def test_superseded_ledger_proves_a_recorded_by_sha_without_refs_or_reviews(
    tmp_path: Path,
) -> None:
    tree = _tree(tmp_path)
    inputs = tree["root"] / "harness-local" / "agent-workflow"
    ledger = tree["root"] / "evidence/workflow/superseded_lanes.json"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(
        json.dumps(
            {
                "schema": 1,
                "superseded": [
                    {"lane": "theta", "by": "alpha-copy", "by_sha": tree["a1"]},
                    {"lane": "iota", "by": "alpha", "by_sha": tree["b2"]},
                    {"lane": "kappa", "by": "beta-pass2", "by_sha": "f" * 40},
                ],
            }
        ),
        encoding="utf-8",
    )
    lanes = workflow_eval_evidence.load_superseded(tree["root"], inputs, REF)
    assert sorted(lanes["verified"]) == ["theta"]
    assert lanes["verified"]["theta"]["merge"] == tree["a1"]
    assert lanes["unverified"] == ["iota", "kappa"]


def test_has_word_does_not_read_a_landed_name_with_an_underscore() -> None:
    has_word = workflow_eval_evidence._has_word
    assert has_word("landed-systemic-1 tracks the fix", "landed") is False
    assert has_word("landed_systemic-1 tracks the fix", "landed") is False
    assert has_word("landed in land-77", "landed") is True
    assert has_word("superseded_1 is named", "superseded") is False


def test_floor_snapshot_copy_matches_the_shipped_shared_snapshot() -> None:
    floor = json.loads(FLOOR_SNAPSHOT.read_text(encoding="utf-8"))
    as_of = str(floor.get("as_of", ""))
    records = (
        shared_checkout(ROOT) / "harness-local" / "agent-workflow" / "records" / "workflow-eval"
    )
    stamped = records / "snapshots" / f"{as_of.replace(':', '')}.json"
    live_path = stamped if stamped.is_file() else records / "latest.json"
    if not live_path.is_file():
        pytest.skip(f"no shared workflow-eval snapshot on this machine ({live_path})")
    live = json.loads(live_path.read_text(encoding="utf-8"))
    if live.get("as_of") != as_of:
        pytest.skip(
            f"shared snapshot is now {live.get('as_of')}; floor extract is pinned at {as_of}"
        )
    floor_metrics = floor.get("metrics", {})
    live_metrics = live.get("metrics", {})
    problems: list[str] = []
    for ref in _metric_paths(floor_metrics):
        actual = _lookup(floor_metrics, ref)
        expected = _lookup(live_metrics, ref)
        if actual != expected:
            problems.append(f"{ref}: floor extract {actual!r} != shipped snapshot {expected!r}")
    rules = json.loads((ROOT / "scripts" / "workflow_eval_rules.json").read_text("utf-8"))
    for row in rules.get("thresholds", []):
        for ref in row.get("floor_metrics", []):
            if _lookup(floor_metrics, str(ref)) is None:
                problems.append(
                    f"{row.get('metric')}: floor_metrics names {ref!r} absent from the extract"
                )
    assert not problems, "\n".join(problems)
