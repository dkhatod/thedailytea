"""Falsifiers for `scripts/defect_replay.py` — the regression corpus' measuring instrument.

The claim the tool makes is *"this defect would have been caught"*, and every test here attacks one
half of it. The most important one is `test_a_replay_whose_parent_already_has_the_fix_is_missed`:
a tool that can only print RED is not measuring anything, so the suite proves GREEN is reachable
before it believes any red.

Two seams keep this cheap and honest: `mine_fn`/`replay_fn` on `main` (the exit contract without a
worktree) and `runner` on `replay` (a real `pytest` in a three-file repository in `tmp_path`). The
production runner — `scripts/memguard.sh` + `uv run pytest` — is exercised by the corpus run itself,
not here.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import scripts.defect_replay as dr  # pyrefly: ignore[missing-import]
from harness.core import proc  # pyrefly: ignore[missing-import]

BUGGY = "def answer():\n    return 'wrong'\n"
FIXED = "def answer():\n    return 'right'\n"
TEST_ANSWER = "from buggy import answer\n\n\ndef test_answer():\n    assert answer() == 'right'\n"
#: The fix adds the helper the test imports: the parent can import the module and not the name.
WITH_HELPER = "def answer():\n    return 'right'\n\n\ndef make():\n    return 1\n"
TEST_HELPER = "from buggy import make\n\n\ndef test_make():\n    assert make() == 1\n"


def _git(repo: Path, *args: str) -> str:
    ran = proc.run(["git", *args], cwd=repo)
    assert ran.code == 0, f"git {args}: {ran.output}"
    return ran.stdout


def _commit(repo: Path, message: str, files: dict[str, str | None]) -> str:
    for name, text in files.items():
        path = repo / name
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A git repository a replay can be run in: no project files, no database, three commits."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "harness@example.com")
    _git(tmp_path, "config", "user.name", "Harness Test")
    _commit(tmp_path, "feat: a module and no test", {"buggy.py": BUGGY})
    return tmp_path


def _runner(worktree: Path, nodeids: tuple[str, ...]) -> proc.Ran:
    """The real thing, minus uv: pytest in the worktree, so classification meets real output."""
    # `-B`: no bytecode. The parent run caches `buggy.py` and the control run resets the tree to a
    # fix whose file is the *same size* ('wrong' -> 'right'), so a pyc written in the same second is
    # accepted as fresh and the control run reads the parent's answer. It made this test flaky 1 in
    # 2 until it was named. The production runner sets PYTHONDONTWRITEBYTECODE for the same reason.
    return proc.run(
        [sys.executable, "-B", "-m", "pytest", "-q", "-rA", *nodeids],
        cwd=worktree,
        timeout=120,
    )


def test_mine_keeps_only_a_fix_that_changes_code_and_adds_a_python_test(repo: Path) -> None:
    wanted = _commit(
        repo,
        "fix(thing): the answer says the right word",
        {"buggy.py": FIXED, "tests/test_a.py": TEST_ANSWER},
    )
    only_test = _commit(
        repo, "fix: only the test", {"tests/test_b.py": "def test_b():\n    assert True\n"}
    )
    only_code = _commit(repo, "fix: only the code", {"buggy.py": BUGGY})
    frontend = _commit(
        repo,
        "fix(ui): a vitest hunk",
        {"buggy.py": FIXED, "frontend/x.test.ts": "it('x', () => {})\n"},
    )

    mined = dr.mine(repo)

    assert [one.sha for one in mined.candidates] == [wanted], (
        "a fix without both sides is not a defect we can replay"
    )
    assert mined.candidates[0].tests == ("tests/test_a.py",)
    assert mined.candidates[0].fixed == ("buggy.py",)
    assert mined.excluded_non_python == 1, "a frontend-only test side is counted, not dropped"
    assert (
        only_test and only_code and frontend
    )  # named so a filter change cannot silently keep them


def test_the_test_side_hunks_become_module_and_class_node_ids(repo: Path) -> None:
    sha = _commit(
        repo,
        "fix: two shapes of test",
        {
            "buggy.py": FIXED,
            "tests/test_mixed.py": (
                "def test_module_level():\n    assert True\n\n\n"
                "class TestDesk:\n    def test_method(self):\n        assert True\n"
            ),
        },
    )

    by_file = dr.test_side_nodeids(repo, sha, ("tests/test_mixed.py",))

    assert by_file == {
        "tests/test_mixed.py": (
            "tests/test_mixed.py::test_module_level",
            "tests/test_mixed.py::TestDesk::test_method",
        )
    }, "a class method needs its class in the id or pytest answers 'no tests ran'"


def test_a_changed_test_with_no_new_function_falls_back_to_the_whole_file(repo: Path) -> None:
    _commit(repo, "feat: a test exists", {"buggy.py": BUGGY, "tests/test_t.py": TEST_ANSWER})
    tightened = TEST_ANSWER.replace(
        "assert answer() == 'right'", "assert answer() == 'right', answer()"
    )
    sha = _commit(repo, "fix: tighten the same test", {"tests/test_t.py": tightened})

    assert dr.test_side_nodeids(repo, sha, ("tests/test_t.py",)) == {
        "tests/test_t.py": ("tests/test_t.py",)
    }, "no new function named: the file itself is the honest selection"


def test_a_defect_is_caught_when_its_test_fails_on_the_parent_tree(repo: Path) -> None:
    sha = _commit(repo, "fix: the answer", {"buggy.py": FIXED, "tests/test_a.py": TEST_ANSWER})
    candidate = dr.candidate(repo, sha)

    replay = dr.replay(candidate, root=repo, runner=_runner, control=True)

    assert replay.verdict == "caught", replay
    assert replay.nodeids == ("tests/test_a.py::test_answer",)
    assert replay.failed == ("tests/test_a.py::test_answer",), (
        "the red must name the test that caught it"
    )
    assert replay.exit_code == 1
    assert replay.control == "green", (
        "the same test must pass on the fix commit, or the catch is a broken test"
    )


def test_a_replay_whose_parent_already_has_the_fix_is_missed(repo: Path) -> None:
    """The induced falsifier. A tool that cannot print GREEN is not measuring the suite."""
    _commit(repo, "feat: the answer is already right", {"buggy.py": FIXED})
    sha = _commit(
        repo, "fix: a comment, and a test that proves nothing", {"tests/test_a.py": TEST_ANSWER}
    )

    replay = dr.replay(dr.candidate(repo, sha), root=repo, runner=_runner)

    assert replay.verdict == "missed", replay
    assert replay.exit_code == 0
    assert replay.failed == ()
    assert "GREEN" in dr.line(replay)


def test_a_test_that_cannot_import_is_an_error_class_not_a_catch(repo: Path) -> None:
    """The fix added the helper the test imports, so the parent cannot even collect the file."""
    sha = _commit(
        repo,
        "fix: a helper the test needs",
        {
            "buggy.py": WITH_HELPER,
            "tests/test_h.py": TEST_HELPER,
        },
    )

    replay = dr.replay(dr.candidate(repo, sha), root=repo, runner=_runner)

    assert replay.verdict == "error", replay
    assert replay.detail.startswith("collection"), replay.detail
    assert replay.failed == (), "a collection error must never be reported as a catch"


def test_measuring_nothing_exits_two(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(dr, "mine", lambda *a, **k: dr.Mined(0, 0, ()))
    code = dr.main([])
    printed = capsys.readouterr()
    assert code == 2, "an empty table is exit 2, never a green 0"
    assert "measured nothing" in (printed.out + printed.err)


def test_every_replay_erroring_exits_two(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sha = _commit(
        repo,
        "fix: a helper the test needs",
        {
            "buggy.py": WITH_HELPER,
            "tests/test_h.py": TEST_HELPER,
        },
    )

    code = dr.main(
        ["--sha", sha],
        root=repo,
        replay_fn=lambda *a, **k: dr.replay(dr.candidate(repo, sha), root=repo, runner=_runner),
    )
    printed = capsys.readouterr()

    assert code == 2, "measured nothing: no red, no green"
    assert "error" in printed.out


def test_the_corpus_file_records_the_command_and_the_evidence(tmp_path: Path) -> None:
    candidate = dr.Candidate(
        sha="a" * 40,
        date="2026-12-01 10:00:00 +0000",
        subject="fix(thing): the answer says the right word",
        tests=("tests/test_a.py",),
        fixed=("buggy.py",),
    )
    replay = dr.Replay(
        candidate=candidate,
        verdict="caught",
        detail="failed",
        nodeids=("tests/test_a.py::test_answer",),
        failed=("tests/test_a.py::test_answer",),
        exit_code=1,
        seconds=1.5,
        receipt="MEMGUARD: ok: peak 120 MB of cap 3072 MB, 1s of 420s allowed, exit 1; command: x",
        control="green",
    )
    out = tmp_path / "corpus.json"

    code = dr.main(
        ["--sample", "1", "--corpus", str(out)],
        mine_fn=lambda *a, **k: dr.Mined(1, 0, (candidate,)),
        replay_fn=lambda *a, **k: replay,
    )

    assert code == 0
    corpus = json.loads(out.read_text())
    entry = corpus["defects"][0]
    assert entry["sha"] == "a" * 40
    assert entry["defect"] == "the answer says the right word", "one line a reader can act on"
    assert entry["tests"] == ["tests/test_a.py::test_answer"]
    assert entry["evidence"]["failed"] == ["tests/test_a.py::test_answer"]
    assert entry["command"] == f"uv run python scripts/defect_replay.py --sha {'a' * 40} --control"
    assert corpus["sample"]["caught"] == 1


def test_the_guard_rejects_a_corpus_whose_sha_is_gone_and_a_catch_without_a_red(
    tmp_path: Path,
) -> None:
    corpus = tmp_path / "corpus.json"
    corpus.write_text(
        json.dumps(
            {
                "defects": [
                    {
                        "sha": "f" * 40,
                        "verdict": "caught",
                        "tests": ["tests/test_a.py::test_answer"],
                        "evidence": {"exit": 1, "failed": [], "receipt": ""},
                    }
                ]
            }
        )
    )

    problems = dr.corpus_problems(corpus, root=Path.cwd())

    assert any("does not resolve" in one for one in problems), problems
    assert any("no failing node id" in one for one in problems), problems
