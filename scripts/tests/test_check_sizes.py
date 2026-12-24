"""`--changed` answers a lane's own question: did the files *I* touched grow past budget?

The repo-wide run is red for files no lane owns, so "is this red mine?" died in noise and every
lane ran it anyway. `ROOT` and `BUDGETS` are module globals, so pointing them at a scratch git
repository makes each claim here end-to-end — real git, real walking, real exit code — without
reading or writing the working tree.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

CEILING = 700  # backend/tests/*.py in check_sizes.SCOPES: a file with no budget gets this
NO_CLAIM = "no claim was made in this checkout"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()  # --write records into it, as in the real tree
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "init")  # HEAD exists, so --changed can diff
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    # A fixture has no claim ledger, and this clone's live claims are not the fixture's lane.
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, NO_CLAIM))
    return repo


def git(repo: Path, *args: str) -> None:
    subprocess.run(  # noqa: S603 - fixed git argv, no shell
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),  # noqa: S607 - on PATH
        cwd=repo,
        check=True,
        capture_output=True,
    )


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def test_changed_names_only_the_lane_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A committed over-budget file nobody touched stays out of the lane's report."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/other_lane.py", CEILING + 5)
    commit(repo, "someone else's red")
    write(repo, "backend/tests/mine.py", CEILING + 1)

    assert check_sizes.main(["--changed"]) == 1
    out = capsys.readouterr().out

    assert f"size: backend/tests/mine.py: {CEILING + 1} lines, budget {CEILING}" in out
    assert "other_lane.py" not in out
    assert "size: 1 changed file(s) checked, 1 over budget, 1 over ceiling" in out

    # The whole tree does see it, so the filter above is doing real work.
    assert check_sizes.main([]) == 1
    assert "other_lane.py" in capsys.readouterr().out


def test_changed_is_green_when_the_lane_files_fit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A green lane exits 0 even though the repo-wide run is red: attribution, not absolution."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/other_lane.py", CEILING + 5)
    commit(repo, "someone else's red")
    write(repo, "backend/tests/mine.py", CEILING)
    check_sizes.BUDGETS.write_text(json.dumps({"backend/tests/mine.py": CEILING}), encoding="utf-8")

    assert check_sizes.main(["--changed"]) == 0
    out = capsys.readouterr().out
    assert "size: 1 changed file(s) checked, 0 over budget, 0 over ceiling" in out
    assert "vacuous" not in out
    assert check_sizes.main([]) == 1


def test_changed_honours_an_explicit_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--changed origin/main` reaches branch commits that HEAD alone would hide."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/grown.py", 10)
    commit(repo, "small")
    write(repo, "backend/tests/grown.py", CEILING + 1)
    commit(repo, "grown past budget")

    # The committed growth is invisible to HEAD, so this form refused instead of reading green:
    # the exit code is the verdict a lane reads, and it must not say "checked" about nothing.
    assert check_sizes.main(["--changed"]) == 2
    out = capsys.readouterr().out
    assert "size: refused" in out, out
    assert "changed file(s) checked" not in out, out

    assert check_sizes.main(["--changed", "HEAD~1"]) == 1
    assert f"grown.py: {CEILING + 1} lines" in capsys.readouterr().out


def test_changed_refuses_to_record_budgets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Re-recording budgets from a filtered run would launder every other file's red away."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/mine.py", 10)

    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "--write"])

    assert exit_info.value.code != 0
    assert "not allowed with" in capsys.readouterr().err
    assert not check_sizes.BUDGETS.exists()

    # `--write` on its own still records, so the guard blocks only the ambiguous pair.
    assert check_sizes.main(["--write"]) == 0
    assert check_sizes.BUDGETS.exists()


def test_changed_with_an_unknown_base_fails_instead_of_passing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in the base ref must not read as 'no changed files, all good'."""
    make_repo(tmp_path, monkeypatch)

    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "no-such-ref"])

    assert exit_info.value.code != 0
    assert "git diff" in str(exit_info.value)


def test_recorded_over_ceiling_file_is_named_debt_not_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hard ceiling is a design prompt; the recorded budget is the ratchet.

    `docs/decisions.md` rule (4), debt is named never hidden: a file over 700 that sits at its
    recorded budget is the known-red baseline written down by `--write`. Failing it here makes a
    re-recorded tree red forever, and `--write` is the documented way to write the baseline down.
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/debt.py", CEILING + 40)
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/debt.py": CEILING + 40}), encoding="utf-8"
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/debt.py": "existing named debt; split when next changed"}),
        encoding="utf-8",
    )

    assert check_sizes.main([]) == 0
    out = capsys.readouterr().out
    assert f"backend/tests/debt.py: {CEILING + 40} lines, over ceiling {CEILING}" in out
    assert "0 over budget, 1 over ceiling" in out  # at its budget: debt, not growth
    assert "named debt" in out

    # One line over the recorded budget is still the growth the ratchet exists to stop.
    write(repo, "backend/tests/debt.py", CEILING + 41)
    assert check_sizes.main([]) == 1
    assert f"budget {CEILING + 40}" in capsys.readouterr().out


def test_base_treats_debt_that_predates_the_change_as_standing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file already over budget at BASE and untouched since is not this change's failure."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/big.py", CEILING + 50)
    commit(repo, "base: already over its budget")
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/big.py": CEILING}), encoding="utf-8"
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/big.py": "existing named debt; split when next changed"}),
        encoding="utf-8",
    )
    out, _err = capsys.readouterr()
    assert check_sizes.main(["--base", "HEAD"]) == 0
    out, _err = capsys.readouterr()
    assert "standing debt" in out
    assert "over budget" in out


def test_base_fails_when_a_file_grows_past_its_size_at_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Growth since BASE is the failure the gate exists for, even from an already-over file."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/big.py", CEILING + 50)
    commit(repo, "base: already over its budget")
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/big.py": CEILING}), encoding="utf-8"
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/big.py": "existing named debt; split when next changed"}),
        encoding="utf-8",
    )
    write(repo, "backend/tests/big.py", CEILING + 51)
    assert check_sizes.main(["--base", "HEAD"]) == 1
    out, _err = capsys.readouterr()
    assert f"was {CEILING + 50} at HEAD" in out


def test_base_with_an_unknown_ref_fails_instead_of_passing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A typo in the base ref must not read as 'nothing grew'."""
    make_repo(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        check_sizes.main(["--base", "no-such-ref"])


def touch(repo: Path, rel: str) -> None:
    """Edit a file without changing its line count: the lane that touches debt it did not grow."""
    path = repo / rel
    path.write_text(path.read_text().replace("x0 =", "y0 =", 1))


def test_a_clean_lane_on_a_dirty_branch_prints_your_line_then_the_branch_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The measured complaint: `544 changed, 15 over ceiling` never says whether one is yours.

    The branch has a neighbour's over-budget file that predates this lane's base; the lane's own
    file fits. Both numbers print, the verdict is the lane's, and the branch's debt is named on a
    line of its own - because "is one of them mine?" is a question only the names answer.
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/theirs.py", CEILING + 5)
    commit(repo, "a neighbour's file, over budget")
    write(repo, "backend/tests/mine.py", 60)
    commit(repo, "mine, under budget")
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/theirs.py": CEILING, "backend/tests/mine.py": 60}),
        encoding="utf-8",
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/theirs.py": "existing named debt"}),
        encoding="utf-8",
    )

    assert check_sizes.main(["--changed", "HEAD~2", "--base", "HEAD~1"]) == 0
    out = capsys.readouterr().out

    assert "size: 1 changed file(s) of yours · 0 over budget · 0 over ceiling" in out, out
    assert "branch: 2 changed · 1 over budget · 1 over ceiling" in out, out
    assert "yours since HEAD~1" in out, out
    # The branch's red never prints as a red of yours, and it is named so a reader can rule it out.
    assert f"size: backend/tests/theirs.py: {CEILING + 5} lines" not in out, out
    assert "theirs.py" in out and "standing debt" in out, out


def test_a_red_of_your_own_still_reds_and_your_line_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No verdict may become more permissive: your line names the file, and the exit is 1."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/theirs.py", CEILING + 5)
    commit(repo, "a neighbour's file, over budget")
    write(repo, "backend/tests/mine.py", 60)
    commit(repo, "mine, under budget")
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/theirs.py": CEILING, "backend/tests/mine.py": CEILING}),
        encoding="utf-8",
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/theirs.py": "existing named debt"}),
        encoding="utf-8",
    )
    write(repo, "backend/tests/mine.py", CEILING + 1)  # grown past the budget it sat at

    assert check_sizes.main(["--changed", "HEAD~2", "--base", "HEAD~1"]) == 1
    out = capsys.readouterr().out

    assert "size: 1 changed file(s) of yours · 1 over budget (backend/tests/mine.py)" in out, out
    assert f"size: backend/tests/mine.py: {CEILING + 1} lines, budget {CEILING}" in out, out
    assert "branch: 2 changed · 2 over budget · 2 over ceiling" in out, out


def test_your_own_debt_unchanged_is_named_and_does_not_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file of yours over a budget it already exceeded at your base is debt, not this change."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "size_budgets.json").write_text(
        json.dumps({"backend/tests/debt.py": 700}), encoding="utf-8"
    )
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({"backend/tests/debt.py": "existing named debt"}), encoding="utf-8"
    )
    write(repo, "backend/tests/debt.py", CEILING + 5)
    write(repo, "backend/tests/theirs.py", CEILING + 5)
    commit(repo, "two files over budget, one mine")
    touch(repo, "backend/tests/debt.py")  # in my change set, exactly the size it was

    assert check_sizes.main(["--changed", "HEAD~1", "--base", "HEAD"]) == 0
    out = capsys.readouterr().out

    assert "size: 1 changed file(s) of yours · 0 over budget · 0 over ceiling" in out, out
    assert "backend/tests/debt.py" in out and "standing debt" in out, out
    assert "branch: 2 changed · 2 over budget · 2 over ceiling" in out, out


def test_a_claimed_base_splits_without_a_base_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--changed origin/main` alone must split: the base is the one this lane's claim recorded."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/theirs.py", CEILING + 5)
    commit(repo, "a neighbour's file, over budget")
    write(repo, "backend/tests/mine.py", 60)
    commit(repo, "mine, under budget")
    monkeypatch.setattr(
        check_sizes,
        "ledger_base",
        lambda: ("HEAD~1", 'recorded when lane "split" claimed these paths, just now'),
    )
    check_sizes.BUDGETS.write_text(json.dumps({"backend/tests/mine.py": 60}), encoding="utf-8")
    write(repo, "backend/tests/mine.py", CEILING + 1)

    assert check_sizes.main(["--changed", "HEAD~2"]) == 1
    out = capsys.readouterr().out

    assert "size: 1 changed file(s) of yours · 1 over budget (backend/tests/mine.py)" in out, out
    assert 'yours since HEAD~1 (recorded when lane "split" claimed these paths, just now)' in out, (
        out
    )


def test_it_says_it_cannot_split_instead_of_guessing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No claim, no base: one set, the old line, the branch's verdict - and the reason printed."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/theirs.py", CEILING + 5)
    commit(repo, "over budget")

    assert check_sizes.main(["--changed", "HEAD~1"]) == 1
    out = capsys.readouterr().out

    assert "size: 1 changed file(s) checked, 1 over budget, 1 over ceiling" in out, out
    assert f"size: cannot split: {NO_CLAIM}" in out, out
    assert "changed file(s) of yours" not in out, out


def test_an_unrecorded_ge_50_file_fails_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/fresh.py", 60)
    assert check_sizes.main([]) == 1
    out = capsys.readouterr().out
    assert "backend/tests/fresh.py: 60 lines, no recorded budget row" in out
    check_sizes.BUDGETS.write_text(json.dumps({"backend/tests/fresh.py": 60}), encoding="utf-8")
    assert check_sizes.main([]) == 0


def test_an_unreasoned_budget_raise_against_the_base_fails_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, monkeypatch)
    rel = "backend/tests/mine.py"
    write(repo, rel, 60)
    check_sizes.BUDGETS.write_text(json.dumps({rel: 60}), encoding="utf-8")
    commit(repo, "base: recorded 60")
    write(repo, rel, 70)
    check_sizes.BUDGETS.write_text(json.dumps({rel: 70}), encoding="utf-8")
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "HEAD", "--base", "HEAD"])
    assert exit_info.value.code != 0
    err = capsys.readouterr().err
    assert rel in err and "no written reason" in err
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({rel: "measured row grew ten; within ceiling"}), encoding="utf-8"
    )
    assert check_sizes.main(["--changed", "HEAD", "--base", "HEAD"]) == 0


def test_a_budget_raise_with_a_stale_reason_fails_the_base_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, monkeypatch)
    rel = "backend/tests/mine.py"
    write(repo, rel, 60)
    check_sizes.BUDGETS.write_text(json.dumps({rel: 60}), encoding="utf-8")
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({rel: "first raise reason; within ceiling"}), encoding="utf-8"
    )
    commit(repo, "base: recorded 60 with a reason")
    write(repo, rel, 70)
    check_sizes.BUDGETS.write_text(json.dumps({rel: 70}), encoding="utf-8")
    commit(repo, "hand edit raise keeping the old reason")
    with pytest.raises(SystemExit) as exit_info:
        check_sizes.main(["--changed", "HEAD~1", "--base", "HEAD~1"])
    assert exit_info.value.code != 0
    err = capsys.readouterr().err
    assert rel in err and "no written reason" in err
    (repo / "scripts" / "size_debt_reasons.json").write_text(
        json.dumps({rel: "fresh reason for this raise; within ceiling"}), encoding="utf-8"
    )
    assert check_sizes.main(["--changed", "HEAD~1", "--base", "HEAD~1"]) == 0


def test_files_under_fifty_lines_are_exempt_and_say_so_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A 16-line budget is noise: two documented fields must not be a gate failure."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/tiny.py", 20)
    write(repo, "backend/tests/small.py", 30)
    check_sizes.BUDGETS.write_text(
        json.dumps({"backend/tests/tiny.py": 16, "backend/tests/small.py": 5}),
        encoding="utf-8",
    )

    assert check_sizes.main([]) == 0
    out = capsys.readouterr().out
    assert "2 file(s) under 50 lines" in out
    assert out.count("under 50 lines") == 1  # once for the tree, never per file

    # From 50 lines the recorded number is design signal again.
    write(repo, "backend/tests/edge.py", 51)
    check_sizes.BUDGETS.write_text(json.dumps({"backend/tests/edge.py": 50}), encoding="utf-8")
    assert check_sizes.main([]) == 1
    assert "budget 50" in capsys.readouterr().out

    write(repo, "backend/tests/stale.py", 60)
    check_sizes.BUDGETS.write_text(json.dumps({"backend/tests/stale.py": 20}), encoding="utf-8")
    assert check_sizes.main([]) == 1
    out = capsys.readouterr().out
    assert "backend/tests/stale.py: 60 lines, no recorded budget row" in out


def test_scripts_is_a_scope_so_a_giant_script_is_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Witnessed at HEAD: a 2,500-line `scripts/` file was reported as 0 checked."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "scripts/zz_giant.py", 701)

    assert check_sizes.main(["--changed"]) == 1
    out = capsys.readouterr().out

    assert "scripts/zz_giant.py: 701 lines, budget 700" in out
    assert "outside every scope" not in out


def test_a_changed_file_outside_every_scope_is_named_not_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A whole code root nobody scoped must fail as unmeasured, never pass as clean."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "elsewhere/giant.py", 800)

    assert check_sizes.main(["--changed"]) == 1
    out = capsys.readouterr().out

    assert (
        "size: 1 changed file(s) are outside every scope, so they were not measured: "
        "elsewhere/giant.py" in out
    )
    assert "vacuous" not in out


def test_every_python_package_under_harness_is_scoped() -> None:
    """ADR 0189 added `harness/core` after the table was written, so a lane touching it was told
    "outside every scope" — a wrong red, read as a real one twice.

    This reads the real tree (`ROOT`, not a scratch repo) on purpose: the defect is a directory
    that exists here and has no `SCOPES` row, and only the real directories can catch the next
    package ADR 0189 spawns before a lane finds it by being wrongly failed.
    """
    py_scopes = [root for root, suffix, _ceiling in check_sizes.SCOPES if suffix == ".py"]
    directories = {
        path.parent.relative_to(check_sizes.ROOT).as_posix()
        for path in (check_sizes.ROOT / "harness").rglob("*.py")
        if not check_sizes.exempt(path.relative_to(check_sizes.ROOT).as_posix())
    }
    unscoped = sorted(
        directory
        for directory in directories
        if not any(directory == scope or directory.startswith(f"{scope}/") for scope in py_scopes)
    )

    # A wrong ROOT walks nothing and would pass this test vacuously: green must mean measured.
    assert directories, "no python package found under harness/: the walk is broken, not the table"
    assert not unscoped, f"harness package(s) no SCOPES row measures: {unscoped}"


def test_an_unreadable_file_fails_instead_of_counting_as_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`chmod 000` on an 800-line file read as empty and passed at HEAD."""
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/hidden.py", 800)
    path = repo / "backend/tests" / "hidden.py"
    path.chmod(0)
    try:
        try:
            path.read_text()
        except OSError:
            pass
        else:
            pytest.skip("this user can read a chmod 000 file, so the case cannot be built")
        with pytest.raises(SystemExit) as exit_info:
            check_sizes.main([])
        assert "cannot read" in str(exit_info.value)
    finally:
        path.chmod(0o644)
