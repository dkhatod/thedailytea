"""Red-first proofs for `scripts/merge_audit.py` — merge resolutions are audited, not trusted.

SELF-IMPROVE rot #13: at land-77 a conflict resolution took `--ours` on a whole file and dropped
the incoming lane's *non-conflicting* hunk too (the `test_receipt_lane.py` 30 s holder reverted to
6 s), and `backend-reds-at-land77-1` found the same shape twice more. Nothing compared each
incoming branch's hunks to the merged tree.

Every case builds a real git repository in `tmp_path` (no worktree of this repo, no venv), merges
a lane branch, and asks the audit what that merge lost. Each red case fails on the audit's exit
code before the tool exists and on the finding's branch/path/hunk after.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
for _path in (str(REPO), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_precheck  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import merge_audit  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402

# why: fifteen lines so two sides touch different lines; seven conflicted · ADR-0198
BASE_LINES = list("abcdefghijklmno")
BASE_F = "\n".join(BASE_LINES) + "\n"


def _f(**edits: str) -> str:
    """`f.txt` with the named lines replaced: `_f(b="B2", f="F2")`."""
    return "\n".join(edits.get(one, one) for one in BASE_LINES) + "\n"


def _git(cwd: Path, *args: str) -> str:
    ran = proc.run(("git", *args), cwd=cwd, timeout=60)
    assert ran.code == 0, f"git {' '.join(args)}: {ran.stderr}"
    return str(ran.stdout)


def _commit(tree: Path, message: str) -> None:
    _git(tree, "add", "-A")
    _git(tree, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message)


def _write(tree: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A fresh git repository on `main` with one tracked file and one commit."""
    tree = tmp_path / "repo"
    tree.mkdir()
    _git(tree, "init", "-q", "-b", "main", ".")
    _git(tree, "config", "user.email", "t@t")
    _git(tree, "config", "user.name", "t")
    _write(tree, {"f.txt": BASE_F})
    _commit(tree, "base")
    return tree


def _base(tree: Path) -> str:
    return _git(tree, "rev-parse", "HEAD").strip()


def _lane(tree: Path, name: str, files: dict[str, str]) -> None:
    """Commit `files` on a lane branch off `main`, then return to `main`."""
    _git(tree, "checkout", "-qb", name, "main")
    _write(tree, files)
    _commit(tree, f"{name}: its work")
    _git(tree, "checkout", "-q", "main")


def _merge_conflict_taking_ours(tree: Path, lane: str) -> None:
    """A real conflict on line 2 of `f.txt`, resolved by taking the whole file from `ours`.

    This is the land-77 shape: the file is taken from one side, so the *non-conflicting* hunk
    further down the file goes with it. (`-X ours` would keep that hunk — measured 18 Dec.)
    """
    merged = proc.run(("git", "merge", "--no-commit", lane), cwd=tree, timeout=60)
    assert merged.code == 1, "the case needs a real conflict"
    _git(tree, "checkout", "--ours", "f.txt")
    _git(tree, "add", "f.txt")
    _git(tree, "commit", "-qm", f"merge {lane}, ours on f.txt")


def _dropped_conflict(tree: Path) -> tuple[str, str]:
    """base + a lane whose 2 hunks (1 conflicting, 1 not) were both dropped by the resolution."""
    base = _base(tree)
    _lane(tree, "lane/x", {"f.txt": _f(b="B2", f="F2")})
    _write(tree, {"f.txt": _f(b="B3")})
    _commit(tree, "main: a conflicting edit on line 2")
    _merge_conflict_taking_ours(tree, "lane/x")
    return base, _base(tree)


def _report(tree: Path, base: str, tip: str | None = None, lanes: tuple[str, ...] = ()) -> Any:
    return merge_audit.report(base, tip=tip or _base(tree), root=tree, lanes=lanes)


def _overrides(tree: Path, entries: list[dict[str, object]]) -> Path:
    path = tree / "harness" / "merge_audit.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"overrides": entries}, indent=2), encoding="utf-8")
    return path


def test_a_whole_file_ours_resolution_drops_both_hunks(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base, tip = _dropped_conflict(repo)
    code = merge_audit.main(["--base", base, "--tip", tip], root=repo)
    out = capsys.readouterr().out
    assert code == 1, out
    dropped = [one for one in out.splitlines() if "DROPPED" in one]
    assert len(dropped) == 2, out
    assert all("lane/x" in one and "f.txt" in one for one in dropped), out
    assert any("hunk 2" in one for one in dropped), "the non-conflicting hunk was not named"
    assert any("F2" in one for one in dropped), "the dropped line's own text is the evidence"


def test_the_report_names_the_lane_the_path_and_the_hunk(repo: Path) -> None:
    base, tip = _dropped_conflict(repo)
    got = _report(repo, base, tip)
    assert [lane.label for lane in got.lanes] == ["lane/x"]
    assert [(one.path, one.hunk) for one in got.findings] == [("f.txt", 1), ("f.txt", 2)]
    assert got.findings[1].branch == "lane/x"
    assert got.overridden == () and got.derived == ()


def test_an_override_makes_a_deliberate_resolution_green_only_with_a_why(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base, tip = _dropped_conflict(repo)
    _overrides(
        repo,
        [
            {
                "branch": "lane/x",
                "path": "f.txt",
                "hunk": 1,
                "why": "kept mainline B3: this lane's line-2 edit was the superseded copy",
                "date": "2026-12-18",
            }
        ],
    )
    assert merge_audit.main(["--base", base, "--tip", tip], root=repo) == 1
    out = capsys.readouterr().out
    assert [one for one in out.splitlines() if "DROPPED" in one] == [
        one for one in out.splitlines() if "DROPPED" in one and "hunk 2" in one
    ], out
    _overrides(
        repo,
        [
            {
                "branch": "lane/x",
                "path": "f.txt",
                "hunk": 1,
                "why": "kept mainline B3: this lane's line-2 edit was the superseded copy",
                "date": "2026-12-18",
            },
            {
                "branch": "lane/x",
                "path": "f.txt",
                "hunk": 2,
                "why": "the 30 s holder is incompatible with the merged fixture; restored in ci76",
                "date": "2026-12-18",
            },
            {
                "branch": "lane/x",
                "path": "nope.py",
                "hunk": 1,
                "why": "a stale reason is reported, not a red",
                "date": "2026-12-18",
            },
        ],
    )
    assert merge_audit.main(["--base", base, "--tip", tip], root=repo) == 0
    out = capsys.readouterr().out
    assert "DROPPED" not in out
    assert "the 30 s holder is incompatible" in out, "the override's reason is printed, not hidden"
    assert "merge-audit: 1 override(s) matched nothing: lane/x nope.py" in out, out
    got = _report(repo, base, tip)
    assert got.findings == ()
    assert [one.hunk for one in got.overridden] == [1, 2]
    assert [one for one in got.stale] == ["lane/x nope.py"]


def test_an_override_without_a_why_refuses_rather_than_blessing_the_drop(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base, tip = _dropped_conflict(repo)
    _overrides(repo, [{"branch": "lane/x", "path": "f.txt", "why": "   "}])
    code = merge_audit.main(["--base", base, "--tip", tip], root=repo)
    out = capsys.readouterr().out
    assert code == 2, out
    assert "NOT MEASURED" in out and "why" in out


def test_a_derived_file_dropped_by_the_merge_is_reported_not_a_finding(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _base(repo)
    _lane(
        repo,
        "lane/y",
        {
            "STATE.md": "next: nothing\n",
            "evidence/worklogs/lanes/lane-y.md": "# lane/y work log\n",
            "scripts/size_budgets.json": '{"f.txt": 7}\n',
        },
    )
    _write(repo, {"f.txt": _f(o="O2")})
    _commit(repo, "main: work on an untouched file")
    _git(repo, "merge", "-s", "ours", "lane/y", "-m", "merge lane/y, reconciled by hand")
    assert merge_audit.main(["--base", base], root=repo) == 0
    out = capsys.readouterr().out
    assert "DROPPED" not in out
    assert "3 derived hunk(s) ignored" in out, out
    got = _report(repo, base)
    assert got.findings == ()
    assert sorted(one.path for one in got.derived) == [
        "STATE.md",
        "evidence/worklogs/lanes/lane-y.md",
        "scripts/size_budgets.json",
    ]


def test_a_clean_merge_has_no_finding(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = _base(repo)
    _lane(repo, "lane/z", {"f.txt": _f(f="F2"), "notes.txt": "a new file\n"})
    _write(repo, {"f.txt": _f(o="O2")})
    _commit(repo, "main: a change the lane did not touch")
    _git(repo, "merge", "--no-edit", "lane/z")
    assert merge_audit.main(["--base", base], root=repo) == 0
    out = capsys.readouterr().out
    assert "DROPPED" not in out and "0 dropped" in out, out
    got = _report(repo, base)
    assert got.findings == () and got.overridden == ()
    assert [lane.label for lane in got.lanes] == ["lane/z"]
    assert got.hunks == 2, "the modified line and the new file are the two hunks inspected"


def test_a_new_file_dropped_by_an_ours_merge_is_a_finding(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _base(repo)
    _lane(repo, "lane/w", {"scripts/new_tool.py": "print('a lane file')\n"})
    _write(repo, {"f.txt": _f(o="O2")})
    _commit(repo, "main: work on an untouched file")
    _git(repo, "merge", "-s", "ours", "lane/w", "-m", "merge lane/w, resolving to main")
    code = merge_audit.main(["--base", base], root=repo)
    out = capsys.readouterr().out
    assert code == 1, out
    assert "lane/w scripts/new_tool.py hunk 1" in out, out


def test_a_squashed_landing_is_audited_only_when_its_lane_is_named(repo: Path) -> None:
    """A squash leaves no merge commit: auto-discovery sees nothing and `--lane` says it."""
    base = _base(repo)
    _lane(repo, "lane/s", {"f.txt": _f(b="B2", f="F2")})
    _write(repo, {"f.txt": _f(o="O2")})
    _commit(repo, "main: a squashed landing that took main's f.txt")
    assert _report(repo, base).findings == ()
    got = _report(repo, base, lanes=("lane/s",))
    assert [(one.path, one.hunk) for one in got.findings] == [("f.txt", 1), ("f.txt", 2)]


def test_the_precheck_has_a_merge_audit_stage_and_it_reds_on_a_dropped_hunk(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    names = [name for name, _action in land_precheck.stages("0" * 40, repo)]
    assert names[0] == "merge-audit", (
        f"a dropped hunk must be the first thing a lander pays for: {names}"
    )
    base, _tip = _dropped_conflict(repo)
    code, detail = land_precheck.stage_merge_audit(base, root=repo)
    assert code == 1, detail
    assert "2 dropped hunk(s)" in detail and "lane/x f.txt hunk 2" in detail, detail
    clean = _clean_repo(repo)
    code, detail = land_precheck.stage_merge_audit(*clean)
    assert code == 0, detail


def test_a_clean_tree_with_no_merge_commit_is_a_green_merge_audit_stage(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _base(repo)
    _write(repo, {"f.txt": _f(o="O2")})
    _commit(repo, "a plain commit, no merge in the range")
    code, detail = land_precheck.stage_merge_audit(base, root=repo)
    assert code == 0, detail
    assert "0 lane(s)" in detail, detail
    assert "DROPPED" not in capsys.readouterr().out


def _clean_repo(tree: Path) -> tuple[str, Path]:
    """A second branch off this scratch repo with a clean merge in it; returns (base, tree)."""
    _git(tree, "checkout", "-qb", "clean-case", "main")
    _write(tree, {"other.txt": "a clean lane file\n"})
    _commit(tree, "clean-case: an added file")
    _git(tree, "checkout", "-q", "main")
    base = _base(tree)
    _write(tree, {"third.txt": "mainline work\n"})
    _commit(tree, "main: an untouched file")
    _git(tree, "merge", "--no-edit", "clean-case")
    return base, tree


def test_a_later_merge_that_drops_an_earlier_lane_is_a_finding(repo: Path) -> None:
    """Rot #13's other shape: a hand resolution at a later merge deletes a line both sides had."""
    base = _base(repo)
    _lane(repo, "lane/a", {"f.txt": _f(b="B2")})
    _write(repo, {"f.txt": _f(b="B2", k="K2")})
    _commit(repo, "main: an untouched line, so lane/a merges instead of fast-forwarding")
    _git(repo, "merge", "--no-edit", "lane/a")
    _lane(repo, "lane/b", {"f.txt": _f(b="B2", f="F2", k="K2")})
    _write(repo, {"f.txt": _f(b="B2", k="K2", n="N2")})
    _commit(repo, "main: an untouched line while lane/b forked")
    _git(repo, "merge", "--no-commit", "lane/b")
    _write(repo, {"f.txt": _f(f="F2", k="K2", n="N2")})
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-qm", "merge lane/b, hand resolution lost lane/a's line")
    got = _report(repo, base)
    assert [(one.branch, one.path, one.hunk) for one in got.findings] == [("lane/a", "f.txt", 1)], (
        got.findings
    )
    assert got.findings[0].merge == _base(repo)


def test_a_later_ordinary_commit_that_rewrites_a_lane_hunk_is_not_a_finding(repo: Path) -> None:
    """An author's later edit is visible in history; only a merge resolution is silent."""
    base = _base(repo)
    _lane(repo, "lane/a", {"f.txt": _f(b="B2")})
    _git(repo, "merge", "--no-edit", "lane/a")
    _write(repo, {"f.txt": _f(b="B2x")})
    _commit(repo, "main: a plain commit that rewrites lane/a's line")
    assert merge_audit.main(["--base", base], root=repo) == 0
    assert _report(repo, base).findings == ()


def test_the_expected_pin_line_reconciled_by_a_merge_is_derived(repo: Path) -> None:
    pin = "scripts/tests/test_script_cli_imports.py"
    _write(repo, {pin: "EXPECTED = 198\n\n\ndef test_pin() -> None:\n    pass\n"})
    _commit(repo, "base: the script population pin")
    base = _base(repo)
    _lane(repo, "lane/p", {pin: "EXPECTED = 199\n\n\ndef test_pin() -> None:\n    pass\n"})
    _write(repo, {pin: "EXPECTED = 200\n\n\ndef test_pin() -> None:\n    pass\n"})
    _commit(repo, "main: the script population grew first")
    merged = proc.run(("git", "merge", "--no-commit", "lane/p"), cwd=repo, timeout=60)
    assert merged.code == 1, "both sides bumped the pin"
    _git(repo, "checkout", "--ours", pin)
    _git(repo, "add", pin)
    _git(repo, "commit", "-qm", "merge lane/p, our EXPECTED")
    got = _report(repo, base)
    assert got.findings == (), got.findings
    assert [one.path for one in got.derived] == [pin]


def test_a_resolution_that_takes_the_incoming_side_drops_the_landed_widening(repo: Path) -> None:
    """Rot #13's own evidence: 30 s landed from one lane, the last merge resolved to 6 s."""
    base = _base(repo)
    _lane(repo, "lane/a", {"f.txt": _f(b="30")})
    _lane(repo, "lane/b", {"f.txt": _f(b="6", k="K2")})
    _write(repo, {"f.txt": _f(b="b", o="O2")})
    _commit(repo, "main: work on an untouched line")
    _git(repo, "merge", "--no-edit", "lane/a")
    merged = proc.run(("git", "merge", "--no-commit", "lane/b"), cwd=repo, timeout=60)
    assert merged.code == 1, "lane/b's 6 and lane/a's landed 30 must conflict"
    _git(repo, "checkout", "--theirs", "f.txt")
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-qm", "merge lane/b, theirs on f.txt")
    got = _report(repo, base)
    assert [(one.branch, one.path, one.hunk) for one in got.findings] == [("lane/a", "f.txt", 1)]
    assert got.findings[0].merge == _base(repo)


def test_a_later_lane_re_adding_a_file_an_earlier_lane_deleted_is_not_a_finding(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Rot #13's mirror: lane/a deletes a file, lane/b deliberately re-adds it.

    The merged tree equals lane/b, so lane/a's deletion being undone is lane/b's visible edit,
    not a silent resolution: 0 findings.
    """
    _write(repo, {"x.txt": "a file lane/a will delete\n"})
    _commit(repo, "base: a file lane/a deletes and lane/b re-adds")
    base = _base(repo)
    _git(repo, "checkout", "-qb", "lane/a", "main")
    _git(repo, "rm", "-q", "x.txt")
    _commit(repo, "lane/a: deletes x.txt")
    _git(repo, "checkout", "-q", "main")
    _write(repo, {"other.txt": "main work so lane/a merges\n"})
    _commit(repo, "main: an untouched file, so lane/a merges")
    _git(repo, "merge", "--no-edit", "lane/a")
    _lane(repo, "lane/b", {"x.txt": "a file lane/a will delete\n"})
    _write(repo, {"third.txt": "work while lane/b forked\n"})
    _commit(repo, "main: an untouched file while lane/b forked")
    _git(repo, "merge", "--no-edit", "lane/b")
    code = merge_audit.main(["--base", base], root=repo)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "DROPPED" not in out and "0 dropped" in out, out
    assert _report(repo, base).findings == ()


def test_a_later_lane_restoring_a_line_an_earlier_lane_removed_is_not_a_finding(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The line-shaped mirror: lane/a removes `two`, lane/b deliberately restores it: 0 findings."""
    _write(repo, {"f.txt": "one\ntwo\nthree\n"})
    _commit(repo, "base: a three-line file")
    base = _base(repo)
    _git(repo, "checkout", "-qb", "lane/a", "main")
    _write(repo, {"f.txt": "one\nthree\n"})
    _commit(repo, "lane/a: removes two")
    _git(repo, "checkout", "-q", "main")
    _write(repo, {"other.txt": "main work so lane/a merges\n"})
    _commit(repo, "main: an untouched file, so lane/a merges")
    _git(repo, "merge", "--no-edit", "lane/a")
    _lane(repo, "lane/b", {"f.txt": "one\ntwo\nthree\n"})
    _write(repo, {"third.txt": "work while lane/b forked\n"})
    _commit(repo, "main: an untouched file while lane/b forked")
    _git(repo, "merge", "--no-edit", "lane/b")
    code = merge_audit.main(["--base", base], root=repo)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "DROPPED" not in out and "0 dropped" in out, out
    assert _report(repo, base).findings == ()
