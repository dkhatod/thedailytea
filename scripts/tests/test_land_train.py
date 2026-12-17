"""The train bites: k branches merge into one tree, one suite at the tip, refusal on every doubt.

Every test states the red on the same input the green uses: two clean branches land with one suite
call and the receipt committed alone; a blocked or missing verdict refuses the whole train before
a merge; a derived conflict resolves and re-derives; a non-derived conflict stops at the last good
merge naming the lane and the files; an already-merged branch is skipped and named; `--dry-run`
changes nothing; a moved remote stops without force; a red suite or a stray file beside the receipt
never pushes. The suite/rederive/floor commands are injected callables (or `--suite-cmd` through
`main`), so no test runs the real suite or touches a database.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

TRUNK = "land/final5"
REVIEWS = "harness-local/agent-workflow/reviews"


def _git(root: Path, *args: str) -> str:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stdout, ran.stderr)
    return ran.stdout


def _try_git(root: Path, *args: str) -> int:
    return proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    ).code


def _repo(tmp_path: Path) -> Path:
    """A temp git repo with a bare `origin` remote holding `land/final5` at the floor."""
    root = tmp_path / "repo"
    root.mkdir()
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-q", str(origin))
    _git(root, "init", "-q", "-b", TRUNK)
    _git(root, "remote", "add", "origin", str(origin))
    files = {
        ".gitignore": "harness-local/\n",
        "a.py": "VALUE = 1\n",
        "evidence/projection/census.json": '{"n": 0}\n',
        "scripts/tests/test_script_cli_imports.py": "EXPECTED = 1\n",
        "scripts/reachable_pins.json": '{"pinned": {}}\n',
        "scripts/tip_stamps.json": "{}\n",
        "harness/report/report.md": "report\n",
        "harness/report/report.html": "<html></html>\n",
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "floor")
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    _git(root, "fetch", "-q", "origin")
    return root


def _floor(root: Path) -> str:
    return _git(root, "rev-parse", TRUNK).strip()


def _remote(root: Path, ref: str = TRUNK) -> str:
    return _git(root, "ls-remote", "origin", f"refs/heads/{ref}").split()[0]


def _lane(root: Path, name: str, files: dict[str, str]) -> str:
    """A branch off the trunk that writes `files` and returns to the trunk."""
    _git(root, "checkout", "-q", "-b", name)
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", f"{name}: change")
    sha = _git(root, "rev-parse", "HEAD").strip()
    _git(root, "checkout", "-q", TRUNK)
    return sha


def _verdict(root: Path, lane: str, blockers: list[dict[str, object]] | None = None) -> None:
    directory = root / REVIEWS
    directory.mkdir(parents=True, exist_ok=True)
    sha = _git(root, "rev-parse", lane).strip()
    (directory / f"{lane.split('/')[-1]}.json").write_text(
        json.dumps(
            {
                "lane": lane,
                "sha": sha,
                "verdict": "trustworthy",
                "blockers": blockers or [],
                "followups": [],
                "could_not_check": [],
            }
        ),
        encoding="utf-8",
    )


class Recorder:
    """The injected command seams: records calls, writes a real-digest receipt, decides verdicts."""

    def __init__(self, *, suite_code: int = 0, strays: tuple[str, ...] = ()) -> None:
        self.suite_code = suite_code
        self.strays = strays
        self.suite_calls = 0
        self.rederive_calls = 0
        self.per_branch: list[str] = []
        self.floor_calls: list[str] = []
        self.tip_audit_calls = 0
        self.own_tests_calls = 0
        self.tree: Path | None = None

    def rederive(self, tree: Path) -> int:
        self.rederive_calls += 1
        (tree / "evidence/projection/census.json").write_text('{"rederived": true}\n')
        return 0

    def suite(self, tree: Path) -> int:
        self.suite_calls += 1
        self.tree = tree
        if self.suite_code != 0:
            return self.suite_code
        receipt = {
            "digest": land_check.tree_digest(tree),
            "sha": land_check.head_sha(tree),
            "passed": 2,
            "failed": 0,
            "skipped": 0,
        }
        (tree / land_check.RECEIPT).write_text(json.dumps(receipt, indent=2) + "\n")
        for rel in self.strays:
            (tree / rel).write_text("stray\n", encoding="utf-8")
        return 0

    def per_branch_cmd(self, tree: Path, base: str) -> int:
        self.per_branch.append(base)
        return 0

    def floor_check(self, tree: Path, base: str) -> int:
        self.floor_calls.append(base)
        return 0

    def tip_audit(self, tree: Path) -> int:
        self.tip_audit_calls += 1
        return 0

    def own_tests(self, tree: Path) -> int:
        self.own_tests_calls += 1
        return 0

    def commands(self) -> land_train.Commands:
        return land_train.Commands(
            rederive=self.rederive,
            suite=self.suite,
            per_branch=self.per_branch_cmd,
            floor_check=self.floor_check,
            tip_audit=self.tip_audit,
            own_tests=self.own_tests,
        )


def _train(root: Path, lanes: list[str], rec: Recorder, tmp_path: Path, **over: object) -> int:
    return land_train.run(
        root,
        lanes,
        base=over.pop("base", None),
        dry_run=bool(over.pop("dry_run", False)),
        commands=rec.commands(),
        worktree_parent=tmp_path,
        **over,
    )


def test_two_clean_branches_land_with_one_suite_and_the_receipt_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0
    assert rec.suite_calls == 1, "the suite runs once at the train tip, not per branch"
    assert rec.per_branch == [floor, floor], "one diff-scoped proof per merged branch"
    assert rec.rederive_calls == 1, "the tip re-derive runs once on a clean-to-clean train"
    tree = rec.tree
    assert tree is not None
    assert (tree / "a.py").read_text() == "VALUE = 2\n"
    assert (tree / "b.py").read_text() == "VALUE = 3\n"
    assert _git(tree, "rev-list", "--merges", "--count", f"{floor}..HEAD").strip() == "2"
    assert _git(tree, "log", "-1", "--name-only", "--pretty=format:", "HEAD").split() == [
        land_check.RECEIPT
    ], "the receipt commit carries the receipt alone"
    receipt = json.loads((tree / land_check.RECEIPT).read_text())
    assert receipt["digest"] == land_check.tree_digest(tree)
    tip = _git(tree, "rev-parse", "HEAD").strip()
    assert _remote(root) == tip, "the remote branch is the pushed train tip"
    assert rec.floor_calls == [floor], "one full floor check at the tip"
    assert rec.tip_audit_calls >= 2, "tip-audit before push and again at the pushed sha"
    assert rec.own_tests_calls == 1
    assert tip in capsys.readouterr().out


def test_a_blocked_verdict_refuses_the_whole_train_naming_the_lane_and_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(
        root,
        "lane/b",
        blockers=[
            {"claim": "one", "command": "x", "exit": 1},
            {"claim": "two", "command": "y", "exit": 1},
        ],
    )
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and "2 blocker" in out
    assert rec.suite_calls == 0 and rec.tree is None
    assert _remote(root) == floor and _git(root, "rev-parse", TRUNK).strip() == floor


def test_a_missing_verdict_refuses_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    rec = Recorder()
    assert _train(root, ["lane/a"], rec, tmp_path) == 2
    out = capsys.readouterr().out
    assert "lane/a" in out and "NOT MEASURED" in out
    assert rec.tree is None


def test_a_derived_conflict_resolves_mechanically_and_rederives(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _lane(root, "lane/a", {"evidence/projection/census.json": '{"n": 1}\n'})
    _lane(root, "lane/b", {"evidence/projection/census.json": '{"n": 2}\n'})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert (tree / "evidence/projection/census.json").read_text() == '{"rederived": true}\n'
    assert _git(tree, "rev-list", "--merges", "--count", "HEAD").strip() != "0"
    assert rec.rederive_calls == 2, "once after the conflict resolution and once at the tip"
    assert "derived" in capsys.readouterr().out.lower()


def test_a_non_derived_conflict_stops_and_names_the_lane_and_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    sha_a = _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    sha_b = _lane(root, "lane/b", {"a.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and "a.py" in out
    assert rec.suite_calls == 0
    assert _remote(root) == floor, "nothing is pushed on a stop"
    tree = rec.tree
    worktrees = _git(root, "worktree", "list", "--porcelain").splitlines()
    paths = [line.split(" ", 1)[1] for line in worktrees if line.startswith("worktree ")]
    train = next((Path(p) for p in paths if p != str(root)), None)
    assert train is not None
    assert _try_git(train, "merge-base", "--is-ancestor", sha_a, "HEAD") == 0
    assert _try_git(train, "merge-base", "--is-ancestor", sha_b, "HEAD") == 1, (
        "stopped at the last good merge: lane/b never landed"
    )
    assert "CONFLICT" not in (train / "a.py").read_text(), "the conflicted merge is aborted"
    assert tree is None


def test_an_already_merged_branch_is_skipped_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    sha = _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    _git(root, "merge", "-q", "--ff-only", sha)
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path, base=sha) == 0
    out = capsys.readouterr().out
    assert "skip" in out and "lane/a" in out
    assert len(rec.per_branch) == 1, "the skipped lane costs no proof"
    tree = rec.tree
    assert tree is not None and (tree / "b.py").read_text() == "VALUE = 3\n"


def test_dry_run_prints_the_plan_and_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    # move the trunk after the branches forked: lane/a's merge is predicted to conflict on a.py
    (root / "a.py").write_text("VALUE = 9\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "trunk moved")
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    head = _git(root, "rev-parse", "HEAD").strip()
    remote = _remote(root)
    worktrees = len(_git(root, "worktree", "list").splitlines())
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path, dry_run=True) == 0
    out = capsys.readouterr().out
    assert "lane/a" in out and "trustworthy" in out
    assert "a.py" in out and "lane/b" in out
    assert rec.suite_calls == 0 and rec.tree is None
    assert _git(root, "rev-parse", "HEAD").strip() == head
    assert _remote(root) == remote
    assert len(_git(root, "worktree", "list").splitlines()) == worktrees


def test_dry_run_refuses_a_blocked_verdict_like_a_real_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a", blockers=[{"claim": "x", "command": "y", "exit": 1}])
    rec = Recorder()
    assert _train(root, ["lane/a"], rec, tmp_path, dry_run=True) == 1
    assert "lane/a" in capsys.readouterr().out


def test_an_empty_list_or_the_integration_branch_itself_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    rec = Recorder()
    assert _train(root, [], rec, tmp_path) == 2
    assert _train(root, [TRUNK], rec, tmp_path) == 2
    out = capsys.readouterr().out
    assert TRUNK in out
    assert rec.tree is None


def test_all_lanes_already_merged_refuses_nothing_to_land(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    sha = _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a")
    _git(root, "merge", "-q", "--ff-only", sha)
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    rec = Recorder()
    assert _train(root, ["lane/a"], rec, tmp_path, base=sha) == 2
    assert "lane/a" in capsys.readouterr().out
    assert rec.suite_calls == 0


def test_a_moved_remote_stops_without_force(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    old = _floor(root)
    _lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    _verdict(root, "lane/b")
    moved = _lane(root, "lane/other", {"c.py": "VALUE = 4\n"})
    _git(root, "push", "-q", "origin", f"{moved}:refs/heads/{TRUNK}")
    rec = Recorder()
    assert _train(root, ["lane/b"], rec, tmp_path, base=old) == 1
    out = capsys.readouterr().out
    assert f"STOP: the remote origin/{TRUNK} moved: expected the floor {old[:10]}" in out
    assert _remote(root) == moved, "the remote is never force-pushed"
    assert rec.suite_calls == 1, "the suite ran once at the tip before the push was refused"


def test_a_red_suite_writes_no_receipt_and_pushes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a")
    rec = Recorder(suite_code=1)
    assert _train(root, ["lane/a"], rec, tmp_path) == 1
    assert rec.suite_calls == 1
    assert _remote(root) == floor
    assert "suite" in capsys.readouterr().out


def test_a_stray_file_beside_the_receipt_refuses_the_receipt_commit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a")
    rec = Recorder(strays=("stray.txt",))
    assert _train(root, ["lane/a"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "stray.txt" in out
    assert _remote(root) == floor


def test_state_md_is_the_trainers_own_page_and_resolves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    (root / "STATE.md").write_text("# Lane x — state\n\nfloor\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "floor state")
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    _lane(root, "lane/a", {"STATE.md": "# Lane a — state\n", "a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"STATE.md": "# Lane b — state\n", "b.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0, capsys.readouterr().out
    tree = rec.tree
    assert tree is not None
    page = (tree / "STATE.md").read_text()
    assert page.startswith("# Land train — state")
    assert "lane/a" in page and "lane/b" in page
    assert "Lane b — state" not in page, "the train keeps its own state page, not a lane's"
    assert (tree / "a.py").read_text() == "VALUE = 2\n"


def test_a_mixed_conflict_still_stops_naming_the_non_derived_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    (root / "STATE.md").write_text("# state\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "floor state")
    _git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    _lane(root, "lane/a", {"STATE.md": "# a\n", "a.py": "VALUE = 2\n"})
    _lane(root, "lane/b", {"STATE.md": "# b\n", "a.py": "VALUE = 3\n"})
    _verdict(root, "lane/a")
    _verdict(root, "lane/b")
    rec = Recorder()
    assert _train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and "a.py" in out
    assert "STATE.md" not in out.split("STOP", 1)[-1].split("\n")[0], (
        "the stop names only the non-derived file"
    )
    assert rec.suite_calls == 0


def test_a_train_of_one_behaves_like_the_single_lander(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    floor = _floor(root)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a")
    rec = Recorder()
    assert _train(root, ["lane/a"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert _git(tree, "rev-list", "--merges", "--count", f"{floor}..HEAD").strip() == "1"
    assert rec.suite_calls == 1
    assert _remote(root) == _git(tree, "rev-parse", "HEAD").strip()


def test_the_cli_suite_cmd_seam_runs_once_and_lands_the_receipt_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    _lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    _verdict(root, "lane/a")
    marker = tmp_path / "suite-calls.txt"
    receipt_script = (
        'python3 -c "'
        f"from pathlib import Path; import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); "
        "import land_check; tree = Path.cwd(); "
        f"Path({str(marker)!r}).open('a').write('x'); "
        "Path('evidence/suite_green.json').write_text(json.dumps({'digest': "
        "land_check.tree_digest(tree), 'sha': land_check.head_sha(tree), 'passed': 1, "
        "'failed': 0, 'skipped': 0}))\""
    )
    ok = "true"
    code = land_train.main(
        [
            "lane/a",
            "--suite-cmd",
            receipt_script,
            "--rederive-cmd",
            ok,
            "--per-branch-cmd",
            ok,
            "--floor-cmd",
            ok,
            "--tip-audit-cmd",
            ok,
            "--own-tests-cmd",
            ok,
            "--worktree-parent",
            str(tmp_path),
        ],
        root=root,
    )
    assert code == 0, capsys.readouterr().out
    assert marker.read_text() == "x", "the injected suite ran exactly once"
    out = capsys.readouterr().out
    tree = Path(
        next(
            line.removeprefix("land-train: train tree ").strip()
            for line in out.splitlines()
            if line.startswith("land-train: train tree ")
        )
    )
    assert _git(tree, "log", "-1", "--name-only", "--pretty=format:", "HEAD").split() == [
        land_check.RECEIPT
    ]


def _make_dry(*args: str) -> str:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"LANES", "BRANCHES", "LANE", "BASE", "ARGS", "MAKEFLAGS", "MFLAGS"}
    }
    ran = proc.run(("make", "-n", "-C", str(REPO), *args), env=env, timeout=60)
    assert ran.code == 0, (ran.code, ran.stdout, ran.stderr)
    return ran.stdout


def test_make_land_train_passes_lanes_and_only_an_explicit_base() -> None:
    bare = _make_dry("land-train", "LANES=lane/a lane/b")
    assert "scripts/land_train.py" in bare
    assert "lane/a" in bare and "lane/b" in bare
    assert "--base" not in bare, f"a bare make land-train must not guess a base: {bare}"
    assert "--base 'abc1234'" in _make_dry("land-train", "LANES=lane/a", "BASE=abc1234")
    assert "lane/a" in _make_dry("land-train", "BRANCHES=lane/a")
    assert "--dry-run" in _make_dry("land-train", "LANES=lane/a", "ARGS=--dry-run")
