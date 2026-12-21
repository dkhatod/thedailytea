"""The lane gate must measure the branch, not the uncommitted diff it can see.

The defect this pins: `make verify-static-changed` selected `git diff --name-only HEAD`, so a lane
that commits - which the protocol asks for every ~10 minutes - selected 0 files on a clean tree,
printed `no python changed - the linters are skipped, not passed`, and closed with `green`. Four
lanes read that as "I ran it" and ran nothing (14 Dec).

Each test here is end-to-end against a real git repository, the way `test_check_sizes.py` does it:
the selection is a fact about two git commands and a base, and a mocked `subprocess` would prove
the mock. `ROOT` and the base resolution are module-level, so a scratch repository can stand in for
the checkout without touching the working tree.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import lanes_ledger  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling
import static_changed  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after SCRIPTS

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"

#: The spawn register `make verify-static-changed` must run whichever arm it takes.
REGISTER = "pytest harness/tests/test_primitive_duplication.py"


def git(repo: Path, *args: str) -> None:
    """One git command in the fixture repository: a failure there is the fixture, never the tool.

    `proc.run` and not `subprocess.run(check=True)`: the repo has one way to start a child, and the
    spawn counter named this line as a raw runner the moment the file landed (`GRANDFATHERED` holds
    a reason per file, and "it is only a test" is not one). A failing git is asserted here with its
    own output, which is the message `check=True` would have raised without.
    """
    ran = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert ran.ok, f"git {' '.join(args)} failed ({ran.code}): {ran.stderr}"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository wired in as this script's root, with one empty commit for a base."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "commit", "--allow-empty", "-qm", "init")
    monkeypatch.setattr(static_changed, "ROOT", repo)
    return repo


def track(repo: Path, branch: str, upstream: str = "main") -> None:
    """Make `branch` track `origin/<upstream>`: the rule's own source of a lane base."""
    git(repo, "config", "remote.origin.url", str(repo))
    git(repo, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
    git(repo, "config", f"branch.{branch}.remote", "origin")
    git(repo, "config", f"branch.{branch}.merge", f"refs/heads/{upstream}")


def commit(repo: Path, *paths: str) -> None:
    git(repo, "add", *paths)
    git(repo, "commit", "-qm", "lane work")


def test_a_committed_python_change_on_a_clean_tree_is_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The reported defect, at its root: every edit is committed, so the tree is clean.

    Red before the fix, because the target asked HEAD - which is the lane's own commit - and got
    an empty set, then printed `green` for the linters it never ran.
    """
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "mine.py").write_text("x = 1\n")
    commit(repo, "scripts/mine.py")

    assert static_changed.main(["--base", "HEAD~1"]) == 0
    out, err = capsys.readouterr()
    assert out.split() == ["scripts/mine.py"], (out, err)
    assert "HEAD~1" in err or "with the working tree" in err, err


def test_an_uncommitted_edit_and_an_untracked_file_both_arrive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other half of the selection: the file created five minutes ago is not in `git diff`."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "clean.py").write_text("x = 1\n")
    commit(repo, "scripts/clean.py")
    (repo / "scripts" / "clean.py").write_text("x = 2\n")
    (repo / "scripts" / "brand_new.py").write_text("y = 1\n")

    assert static_changed.main(["--base", "HEAD"]) == 0
    out, _ = capsys.readouterr()
    assert out.split() == ["scripts/brand_new.py", "scripts/clean.py"], out


def test_a_vacuous_run_names_what_was_compared_and_whispers_nothing_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """0 files selected prints no list, and the words name the base - never a bare `green`."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "notes.md").write_text("prose\n")
    commit(repo, "scripts/notes.md")

    assert static_changed.main(["--base", "HEAD~1"]) == 0
    out, err = capsys.readouterr()
    assert out == "", out
    assert "0 python file(s)" in err and "HEAD~1" in err, err
    assert "green" not in err, err


def test_a_deleted_python_file_is_not_handed_to_the_linters(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane that only deletes selects nothing: ruff cannot lint a file that is gone."""
    repo = make_repo(tmp_path, monkeypatch)
    (repo / "scripts" / "gone.py").write_text("x = 1\n")
    commit(repo, "scripts/gone.py")
    git(repo, "rm", "-q", "scripts/gone.py")
    git(repo, "commit", "-qm", "drop it")  # `git rm` already staged the removal

    assert static_changed.main(["--base", "HEAD~2"]) == 0
    out, err = capsys.readouterr()
    assert out == "", (out, err)


def test_an_unresolvable_base_is_a_refusal_not_an_empty_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in the ref measured nothing, and this gate reports that as exit 2, never exit 0."""
    make_repo(tmp_path, monkeypatch)

    assert static_changed.main(["--base", "no-such-ref"]) == 2
    out, err = capsys.readouterr()
    assert out == "", out
    assert "refused" in err and "no-such-ref" in err, err


def test_print_base_hands_the_ref_to_the_second_gate(capsys: pytest.CaptureFixture[str]) -> None:
    """`--print-base` is stdout-clean for the same reason: the recipe reads it as a ref."""
    assert static_changed.main(["--print-base", "--base", "HEAD~1"]) == 0
    out, _ = capsys.readouterr()
    assert out.strip() == "HEAD~1", out


def test_no_claim_says_the_set_is_the_whole_branch_and_what_narrows_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Measured here 15 Dec: with no claim the set was 709 files and 4 pyrefly errors of other
    lanes' work, which a lane cannot tell from its own red. The clause names the fix, BASE=.

    The base here is HEAD itself: no claim, but git names a base this branch is not far past, so
    there is nothing to widen and only the advisory is owed (the refusal is the test below).
    """
    make_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(
        static_changed,
        "base_for",
        lambda _explicit: ("HEAD", "no claim - the merge base", "merge-base"),
    )

    assert static_changed.main([]) == 0
    _, err = capsys.readouterr()
    assert "pass BASE = the sha your lane started from" in err, err


def head(repo: Path) -> str:
    """The commit a fixture is standing on, so a test can name the ref it asserts about."""
    ran = proc.run(("git", "rev-parse", "HEAD"), cwd=repo)
    assert ran.ok, ran.stderr
    return ran.stdout.strip()


def far_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    """A clone with no claim where the upstream's merge base is `STALE_COMMITS+1` commits back.

    The shape of this feature line, in miniature: origin/main *is* the fork point, so `merge-base`
    answers main itself and the diff is the whole line's work, none of it the lane's own.
    """
    repo = make_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(lanes_ledger, "ROOT", repo)
    fork = head(repo)
    git(repo, "update-ref", "refs/remotes/origin/main", fork)
    track(repo, "main")
    for n in range(verdict_base.STALE_COMMITS + 1):
        (repo / "scripts" / f"work{n}.py").write_text(f"x = {n}\n")
        commit(repo, f"scripts/work{n}.py")
    return repo, fork


def test_no_upstream_refuses_with_pass_base_advice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A stacked branch with no upstream must refuse, not fall back to origin/main's merge-base.

    `git merge-base HEAD @{upstream}` exits 128 there, so the refusal names `BASE=<sha>` and no
    command that fails.
    """
    repo = make_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(lanes_ledger, "ROOT", repo)
    fork = head(repo)
    git(repo, "update-ref", "refs/remotes/origin/main", fork)
    (repo / "scripts" / "mine.py").write_text("x = 1\n")
    commit(repo, "scripts/mine.py")

    assert static_changed.main([]) == 2
    out, err = capsys.readouterr()
    assert out == "", out
    assert "refused, nothing was measured" in err, err
    assert "NOT MEASURED" in err, err
    assert "BASE=<sha>" in err, err
    assert "git merge-base" not in err, f"do not advise a command that exits 128: {err}"
    assert "origin/main" not in err, err


def test_no_claim_and_a_far_base_refuses_instead_of_widening(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect, at its root: no claim, git's only base is main's tip, and the tree is far
    past it.

    Red before the fix: measured 15 Dec on this feature line, the bare target selected 734 python
    files of other lanes' work and tripped 34 latent pyrefly errors the lanes' own nearer bases
    never reach, so the gate certified a tree other than the one it was judging. Now it refuses and
    names the one thing that narrows it, instead of widening from 12 files to 734 in silence.
    """
    far_repo(tmp_path, monkeypatch)
    past = verdict_base.STALE_COMMITS + 1

    assert static_changed.main([]) == 2
    out, err = capsys.readouterr()
    assert out == "", out
    assert "refused, nothing was measured" in err, err
    assert f"{past} commits behind HEAD" in err, err
    assert "BASE = the sha your lane started from" in err, err


def test_a_recorded_claim_is_trusted_at_the_same_distance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The counterexample that keeps the refusal honest: it judges a *guessed* base, not distance.

    Same far base as the test above, but a claim recorded it, so the set is this lane's by a fact
    rather than by git's inference - and `make verdict` already prints that stance for a stale
    claim instead of refusing it. A refusal here would be a wall on the protocol's normal path.
    """
    repo, fork = far_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(
        static_changed,
        "base_for",
        lambda _explicit: (fork, 'recorded when lane "t" claimed these paths', "claim"),
    )

    assert static_changed.main([]) == 0
    out, _ = capsys.readouterr()
    assert len(out.split()) == verdict_base.STALE_COMMITS + 1, out
    assert (repo / "scripts" / "work0.py").is_file()


def test_a_nearer_merge_base_is_used_and_keeps_main_off_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane forked from main before main moved on: git's merge base is nearer, and it is right.

    main gained 30 commits after this lane started. The refusal must not fire here - the base is a
    real fork point one commit back - and the selection must hold this lane's one file and none of
    the 30 main added, which is the difference between a scoped gate and origin/main.
    """
    repo = make_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(lanes_ledger, "ROOT", repo)
    fork = head(repo)
    git(repo, "update-ref", "refs/remotes/origin/main", fork)
    track(repo, "main")
    (repo / "scripts" / "mine.py").write_text("x = 1\n")
    commit(repo, "scripts/mine.py")
    git(repo, "checkout", "-q", "-b", "mainline", fork)
    (repo / "scripts").mkdir(exist_ok=True)  # git does not carry an empty directory across a switch
    for n in range(30):
        (repo / "scripts" / f"others{n}.py").write_text(f"y = {n}\n")
        commit(repo, f"scripts/others{n}.py")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "checkout", "-q", "-")

    assert static_changed.main([]) == 0
    out, err = capsys.readouterr()
    assert out.split() == ["scripts/mine.py"], (out, err)
    assert fork in err, err


def test_the_target_selects_against_a_base_not_against_head_alone() -> None:
    """The Makefile line is the thing that was wrong, so a revert of it has to be red.

    Parsing the recipe is the idiom `scripts/sabotage_discovery.py` already uses for this target:
    the behaviour IS the shell line, and no unit test of the script can see it reverted.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    recipe = text.split("\nverify-static-changed:\n", 1)[1].split("\n\n", 1)[0]
    assert "scripts/static_changed.py" in recipe, recipe
    assert "git diff --name-only --diff-filter=ACMR HEAD" not in recipe, recipe


def test_the_scoped_gate_runs_the_spawn_register_with_no_files_selected() -> None:
    """The register's subject is the *tree*, so a scoped gate has to run it or it runs nothing.

    Measured 15 Dec: two lanes added a raw spawn in a new test file and the pin refused them -- but
    only in the whole suite. `verify-static-changed` selects by import closure, and a test nothing
    imports is invisible to that selection, so the lane gate would have closed green over it. A
    test file that spawns does not import the file it spawns *at*, which is the whole blind spot.

    Parsed rather than run, for the reason the test above gives: the behaviour is the shell line.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    recipe = text.split("\nverify-static-changed:\n", 1)[1].split("\n\n", 1)[0]
    # Both arms: the 0-changed arm returns early, so a line only in the other arm is never run on
    # exactly the branch that touched no python at all but added a spawn in a fixture.
    assert recipe.count(REGISTER) == 2, recipe


# --- the doc sweeps the lane gate runs whole-tree --------------------------------------------
CITATION_GATE = "uv run python scripts/check_doc_citations.py"


def test_verify_static_changed_runs_the_citation_sweep_in_both_its_arms() -> None:
    """A bad citation in a changed doc must red the lane gate, not only verify-fast/verify-docs.

    Measured 17 Dec (review `extraction-probes-1-pass2` followup 2): `verify-static-changed
    BASE=0ddc4e9c1` was green for 51 files while `check_doc_citations.py` exited 1 on a root
    page's citation (`STATE.md:31` -> `explain_provenance.py:569`, range past the file) and
    `test_check_doc_citations.py` was 2 failed; only `verify-docs` and the whole suite ran the
    sweep. Both arms need it: a docs-only commit takes the 0-python arm, where the holes in a page
    live. Parsed rather than run, for the reason the tests above give: the behaviour is the shell
    line, so reverting either line is the mutation this has to bite.
    """
    text = MAKEFILE.read_text(encoding="utf-8")
    scoped = [line for line in text.splitlines() if line.startswith("SCOPED_STATIC = ")]
    assert len(scoped) == 1, scoped
    assert scoped[0].count(CITATION_GATE) == 1, (
        f"the lane gate does not run the doc-citation sweep: {scoped[0]}"
    )
    recipe = text.split("\nverify-static-changed:\n", 1)[1].split("\n\n", 1)[0]
    assert "$(call SCOPED_STATIC,$$files)" in recipe, recipe
    assert recipe.count(CITATION_GATE) == 1, (
        f"the 0-python arm does not run the doc-citation sweep: {recipe}"
    )


def _load_citation_sweep():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "check_doc_citations_for_the_lane_gate", SCRIPTS / "check_doc_citations.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_a_bad_citation_in_a_changed_doc_reds_the_sweep_and_a_clean_one_stays_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The half the Makefile line cannot prove: the sweep's own exit code through `main()`.

    `main()` is what the gate runs (floor, then scan), and it reads `ROOT` through the default
    arguments of four readers and the floor table. Pointing those at a scratch tree with one
    changed doc is the same input the 17 Dec review measured on the real one: `path.py:1` on a
    two-line file is green, `path.py:99` exits 1 naming the range. A test that only parsed the
    Makefile would stay green if the sweep began returning 0 on findings.
    """
    check = _load_citation_sweep()
    (tmp_path / "backend" / "app").mkdir(parents=True)
    (tmp_path / "backend" / "app" / "thing.py").write_text(
        "def keep():\n    return 1\n", encoding="utf-8"
    )
    (tmp_path / "Makefile").write_text("verify-static-changed:\n\t@true\n", encoding="utf-8")
    page = tmp_path / "docs" / "adr" / "0001-a-record.md"
    page.parent.mkdir(parents=True)
    monkeypatch.setattr(check, "FLOOR_CITATIONS", {"root": 0, "docs/": 1, "scripts/": 0})
    for reader in (check.populations, check.read, check.scan, check.seen):
        monkeypatch.setattr(reader, "__defaults__", (tmp_path,))
    page.write_text("# A record\n\nthe keep (`thing.py:1`)\n", encoding="utf-8")
    assert check.main() == 0, capsys.readouterr().err
    page.write_text("# A record\n\nthe keep (`thing.py:99`)\n", encoding="utf-8")
    assert check.main() == 1
    out = capsys.readouterr().out
    assert "thing.py:99" in out and "range past the file" in out, out
