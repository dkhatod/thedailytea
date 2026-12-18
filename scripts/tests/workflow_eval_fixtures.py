"""Throwaway checkout and CLI harness for `test_workflow_eval.py`: one builder, many tests.

The fixture writes a real `git init` repo whose review verdicts, merge/receipt history, tip stamps,
suite receipt, census, reds, worklogs and SELF-IMPROVE rows are known by construction; review files
are stamped before every fixture `as_of` so the mtime cutoff is stable whenever the suite runs.
Split out of `test_workflow_eval.py` at the 700-line ceiling (`test_law_check`/`lanes_harness`
pattern): a fixture module, not a test (the name does not start with `test_`, so nothing collects
it).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "workflow_eval.py"
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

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


#: Fixture files are stamped before every fixture `as_of` so the review mtime cutoff is stable
#: whichever day the suite runs (the checkout's real clock can be after `AS_OF`).
FIXTURE_WHEN = "2026-12-01T00:00:00+00:00"


def _age(path: Path, when: str = FIXTURE_WHEN) -> None:
    stamp = datetime.fromisoformat(when).timestamp()
    os.utime(path, (stamp, stamp))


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
    for name in reviews:
        _age(root / local / "reviews" / name)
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
