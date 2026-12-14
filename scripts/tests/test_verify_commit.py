"""One job, one table: the proofs for a commit are printed together, never reconciled by hand.

The incident these tests exist for: one commit's proofs cost a lane **five** background jobs
(`j258`, `j262`, `j265`, `j268` plus two reds captured in-tree), and every finish message said
"passed" while none said whether the *commit* was right. The table is the evidence, so the rules
below are about the table: every proof is a row, a red is quoted verbatim and never summarised,
the selection is derived from the same join `verify_tally` owns, and the run happens in a tree at
the sha — because the shared checkout's numbers include every other lane's uncommitted work.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verify_commit  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.proc import TIMEOUT, Ran  # noqa: E402  # pyrefly: ignore[missing-import]

ROW = re.compile(
    r"^  (?P<label>\S.*?)\s{2,}(?P<status>PASS|RED)\s+(?P<cost>\d+\.\d s)\s{2,}(?P<detail>.+)$"
)

CENSUS = (
    "# 32 gates catalogued; 52 make targets · 23 with an entry · 1 alias · 28 declared non-gate · "
    "0 unclassified - the last number is the drift, and a target nobody decided is invisible here"
)

GREEN = {
    "static_delta.py": (
        0,
        "static_delta vs origin/main\n\nstatic_delta: PASS — every remaining"
        " failure predates this base\n",
    ),
    "pytest": (0, "83 passed in 12.04s\n"),
    "ruff check": (0, "All checks passed!\n"),
    "ruff format": (0, "19 files already formatted\n"),
    "pyrefly": (0, " INFO 0 errors (1 warning not shown)\n"),
    "check_sizes.py": (0, "size: 9 changed file(s) checked, 0 over budget, 15 over ceiling\n"),
    "explain": (0, f"gate one\n...\n{CENSUS}\n"),
    "check_doc_headings.py": (0, "doc-headings: 0 losses\n"),
    "check_doc_freshness.py": (0, "doc-freshness: 0 stale\n"),
    "rev-parse": (0, "abc1234def0123456789abcdef0123456789abcdef\n"),
}


def _said(argv) -> str:
    """A command as a test names it: an absolute path by its file name.

    A temp directory called `pytest-of-dkat` must not impersonate the `pytest` proof, so only
    absolute elements are reduced — a relative `origin/nope` or `backend/tests/x.py` stays whole.
    """
    return " ".join(
        str(one) if not str(one).startswith("/") else Path(str(one)).name for one in argv
    )


class Fake:
    """A runner that answers by the token a command carries, and records every argv.

    Keyed on a substring of the joined argv — the program file a proof runs (`static_delta.py`)
    or the tool and its flag (`ruff format`) — so a test names the command, not its arguments.
    """

    def __init__(self, answers: dict[str, tuple[int, str]]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, ...]] = []
        self.envs: list[dict[str, str] | None] = []

    def __call__(self, argv, *, cwd=None, timeout=None, env=None) -> Ran:
        said = _said(argv)
        self.calls.append(tuple(str(one) for one in argv))
        self.envs.append(env)
        for token, (code, text) in self.answers.items():
            if token in said:
                return Ran(code, text, "", tuple(argv))
        return Ran(0, "", "", tuple(argv))

    def argv_naming(self, token: str) -> tuple[str, ...]:
        return next(one for one in self.calls if token in _said(one))

    def env_naming(self, token: str) -> dict[str, str] | None:
        return next(
            env for one, env in zip(self.calls, self.envs, strict=True) if token in _said(one)
        )


def stored(**overrides) -> Fake:
    return Fake({**GREEN, **overrides})


def prepared(tmp_path: Path):
    """A `prepare=` that hands back `tmp_path` and never shells out to git."""

    def prepare(sha: str, *, run, root) -> verify_commit.Prepared:
        return verify_commit.Prepared(path=tmp_path, made=2.3, synced=1.1)

    return prepare


def selected(
    tmp_path: Path, *, python=("backend/app/x.py",), frontend=(), tests=("backend/tests/test_x.py",)
):
    """A `select=` that answers with a fixed context, for the table tests."""

    def select(tree: Path, base: str) -> verify_commit.Ctx:
        return verify_commit.Ctx(
            tree=tree, base=base, python=python, tests=tests, frontend=frontend
        )

    return select


def run_all(tmp_path: Path, capsys, fake: Fake, *, select=None, argv=None) -> tuple[int, str]:
    code = verify_commit.main(
        argv or ["--sha", "abc1234def", "--base", "origin/main"],
        run=fake,
        prepare=prepared(tmp_path),
        select_ctx=select or selected(tmp_path),
        logs=tmp_path / "logs",
    )
    return code, capsys.readouterr().out


def test_one_row_per_proof_each_with_its_exit_and_cost(tmp_path: Path, capsys) -> None:
    """Six proofs, six rows: the table *is* the reconciliation, so no row may be folded away."""
    code, printed = run_all(tmp_path, capsys, stored())

    rows = rows_of(printed)
    assert code == 0
    assert [one["status"] for one in rows] == ["PASS"] * 6
    assert all(re.fullmatch(r"\d+\.\d s", one["cost"]) for one in rows), "cost is printed"
    assert "VERDICT: GREEN (6/6)" in printed
    assert [one["label"].split(" ")[0] for one in rows] == [
        "static_delta",
        "pytest",
        "ruff",
        "check_sizes",
        "census",
        "docs",
    ]


def test_a_red_row_quotes_the_first_failing_line_verbatim(tmp_path: Path, capsys) -> None:
    """A summary is not evidence: the failing line itself is in the table, and in the verdict.

    pytest's `-q` short summary truncates the reason to fit one terminal line (`- Ass...`, which
    tells a reader nothing), so `--tb=line` is asked for and the quote prefers that full line —
    the one that appears first in the output.
    """
    red = (
        "=========================== FAILURES ===========================\n"
        "E   AssertionError: a deliberate red\n"
        "backend/tests/test_x.py:9: AssertionError: a deliberate red, for the table's own proof\n"
        "=========================== short test summary info ============================\n"
        "FAILED backend/tests/test_x.py::test_y - AssertionError: assert 1 == 2 - Ass...\n"
        "1 failed, 82 passed in 12.0s\n"
    )
    code, printed = run_all(tmp_path, capsys, stored(pytest=(1, red)))

    failing = next(one for one in rows_of(printed) if one["label"].startswith("pytest"))
    assert code == 0, "a reader, not a gate: the table was produced"
    assert failing["status"] == "RED"
    assert "backend/tests/test_x.py:9: AssertionError: a deliberate red" in printed
    assert "Ass..." not in printed, "the truncated summary is what the full line replaces"
    assert (
        "VERDICT: RED (1/6): backend/tests/test_x.py:9: AssertionError: a deliberate red" in printed
    )


@pytest.mark.parametrize("spelling", ["plain", "resolved"])
def test_the_quoted_line_names_the_file_inside_the_tree(
    tmp_path: Path, capsys, spelling: str
) -> None:
    """The tree is deleted after the run, so a quote holding its absolute path is unreadable.

    Measured 14 Dec 2026: `--tb=line` under xdist printed
    `/private/var/.../verify-commit-85f2332e-t0jxyqtl/tree/scripts/tests/test_zz_broken.py:5:`.
    `/var/...` and `/private/var/...` are two spellings of one directory on this platform, and
    stripping the short one *inside* the long one left `/privatescripts/tests/...` — so both are
    stripped, longest first, and only from the start of the line.
    """
    here = tmp_path / "tree"
    here.mkdir()
    prefix = str(here) if spelling == "plain" else os.path.realpath(here)
    red = f"FAILURES\n{prefix}/backend/tests/test_x.py:9: AssertionError: a deliberate red\n"
    _, printed = run_all(tmp_path, capsys, stored(pytest=(1, red)))

    assert "backend/tests/test_x.py:9: AssertionError: a deliberate red" in printed
    assert str(here) not in printed and os.path.realpath(here) not in printed
    assert "/privatescripts" not in printed, "the short spelling must not eat the long one's tail"


def test_the_pytest_argv_asks_for_one_line_of_traceback(tmp_path: Path, capsys) -> None:
    """`--tb=line` is what makes the quote a line instead of a wrapped traceback."""
    fake = stored(pytest=(1, "FAILED backend/tests/test_x.py::test_y - boom\n"))
    run_all(tmp_path, capsys, fake)

    assert "--tb=line" in fake.argv_naming("pytest")


def test_a_red_row_does_not_stop_the_rows_after_it(tmp_path: Path, capsys) -> None:
    """The whole point of one job: the sixth proof runs even when the first is red."""
    code, printed = run_all(
        tmp_path,
        capsys,
        stored(
            **{
                "static_delta.py": (
                    1,
                    "static_delta: FAIL — this tree introduces 2 static failure(s)\n",
                )
            }
        ),
    )

    assert code == 0
    assert len(rows_of(printed)) == 6
    assert rows_of(printed)[0]["status"] == "RED"
    assert rows_of(printed)[5]["status"] == "PASS"


def test_the_frontend_row_appears_only_when_frontend_files_changed(tmp_path: Path, capsys) -> None:
    """A frontend-only commit must not print six green rows while `npm run check` never ran."""
    code, printed = run_all(
        tmp_path,
        capsys,
        stored(),
        select=selected(tmp_path, frontend=("frontend/src/view.svelte",)),
    )
    assert code == 0
    assert any(one["label"].startswith("frontend") for one in rows_of(printed))
    assert "VERDICT: GREEN (7/7)" in printed

    _, again = run_all(tmp_path, capsys, stored())
    assert not any(one["label"].startswith("frontend") for one in rows_of(again))


def test_a_deleted_module_is_not_handed_to_the_linters(tmp_path: Path, capsys) -> None:
    """A deletion is in the diff and has no bytes: ruff answers E902, a red for the wrong reason.

    Measured 14 Dec 2026 on this branch: `ruff check` over the raw changed list exited 1 with
    `E902 No such file or directory` for `backend/app/composition/pin.py`, which the commit had
    deleted. The tests that named it stay in the selection — a deleted module's owner test is
    exactly the one that must fail if nobody updated it.
    """
    (tmp_path / "backend/app").mkdir(parents=True)
    (tmp_path / "backend/tests").mkdir(parents=True)
    (tmp_path / "backend/app/kept.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "backend/tests/test_x.py").write_text("", encoding="utf-8")
    keep = selected(tmp_path, python=("backend/app/kept.py", "backend/app/gone.py"))

    fake = stored()
    _, printed = run_all(tmp_path, capsys, fake, select=keep)

    lint = next(one for one in rows_of(printed) if one["label"].startswith("ruff"))
    assert "1 changed file(s)" in lint["label"], "the deleted file is not a changed file to lint"
    every = " ".join(" ".join(one) for one in fake.calls)
    assert "backend/app/kept.py" in every and "backend/app/gone.py" not in every


def test_the_pytest_argv_is_the_join_it_derived_not_a_list(tmp_path: Path, capsys) -> None:
    """The selection is derived: the argv is exactly `tests_for`, so a hand list cannot rot."""
    repo = _repo(tmp_path)
    (repo / "backend/app").mkdir(parents=True)
    (repo / "backend/tests").mkdir(parents=True)
    (repo / "backend/app/thing.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "backend/tests/test_thing.py").write_text("backend/app/thing.py\n", encoding="utf-8")
    (repo / "backend/tests/test_other.py").write_text("nothing\n", encoding="utf-8")
    git_commit(repo, "base")
    (repo / "backend/app/thing.py").write_text("x = 2\n", encoding="utf-8")

    fake = stored()
    ctx = verify_commit.select(repo, "HEAD")
    verify_commit.main(
        ["--sha", "abc", "--base", "HEAD"],
        run=fake,
        prepare=prepared(repo),
        select_ctx=lambda tree, base: ctx,
        logs=tmp_path / "logs",
    )

    assert ctx.tests == ("backend/tests/test_thing.py",), "the join found the owner test"
    argv = fake.argv_naming("pytest")
    assert "backend/tests/test_thing.py" in argv
    assert "backend/tests/test_other.py" not in argv
    assert verify_tally.tests_for(["backend/app/thing.py"], list(ctx.tests), root=repo) == list(
        ctx.tests
    )


def test_a_timeout_is_a_red_row_that_names_the_timeout(tmp_path: Path, capsys) -> None:
    """A row that never finished is not a pass, and it is not the code's verdict either."""
    code, printed = run_all(tmp_path, capsys, stored(pytest=(TIMEOUT, "")))

    row = next(one for one in rows_of(printed) if one["label"].startswith("pytest"))
    assert code == 0
    assert row["status"] == "RED"
    assert "TIMED OUT" in row["detail"]
    assert "VERDICT: RED (1/6)" in printed


def test_an_unresolvable_base_names_the_ref_and_exits_non_zero(tmp_path: Path, capsys) -> None:
    """The third proof: a repo without the base says *which* base, and does not print a table."""
    repo = _repo(tmp_path)

    def prepare(sha: str, *, run, root) -> verify_commit.Prepared:
        raise AssertionError("a tree must not be made for a base that cannot be resolved")

    code = verify_commit.main(
        ["--sha", "HEAD", "--base", "origin/nope"],
        run=Fake({"origin/nope": (128, "fatal: Needed a single revision\n"), **GREEN}),
        prepare=prepare,
        select_ctx=verify_commit.select,
        logs=tmp_path / "logs",
        root=repo,
    )

    said = capsys.readouterr()
    assert code == 2
    assert "origin/nope" in (said.err + said.out)
    assert "VERDICT" not in said.out, "no table is produced when the tool could not measure"


def test_a_missing_sha_is_a_usage_error_that_names_it(tmp_path: Path, capsys) -> None:
    code = verify_commit.main(
        ["--base", "origin/main"],
        run=stored(),
        prepare=prepared(tmp_path),
        select_ctx=selected(tmp_path),
        logs=tmp_path / "logs",
        root=tmp_path,
    )
    said = capsys.readouterr()
    assert code == 3
    assert "SHA" in said.err + said.out


def test_the_nested_make_does_not_inherit_what_our_make_exported(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    """`make verify-commit ARGS='--timeout 60'` exports ARGS into every recipe it starts.

    Measured 14 Dec 2026 on the real PR-sized diff: the census row read `no census line in the
    output` and the tree's `make explain` exited 2, because the nested make received
    `ARGS=--timeout 60` and ran `scripts/explain.py --timeout 60`. Nothing about the tree was
    wrong — the table's own environment was.
    """
    monkeypatch.setenv("ARGS", "--timeout 60")
    monkeypatch.setenv("SHA", "4122a4bd5")
    monkeypatch.setenv("VC_BASE", "origin/main")
    fake = stored()

    _, printed = run_all(tmp_path, capsys, fake)

    env = fake.env_naming("explain")
    assert env is not None, "the census runs as a child, with an environment of its own"
    for leaked in ("ARGS", "SHA", "VC_BASE"):
        assert leaked not in env, f"{leaked} reached the nested make"
    row = next(one for one in rows_of(printed) if one["label"].startswith("census"))
    assert row["detail"].startswith("0 unclassified")


def test_the_census_is_read_from_its_line_not_from_the_tail(tmp_path: Path, capsys) -> None:
    """`make explain` prints the census at line 63 of 70: a `tail` silently drops the answer.

    Measured 14 Dec 2026, twice in one night. So the row's fact is parsed from the line, and the
    line is not the last one here — the fixture's trailing prose is what a tail would have shown.
    """
    explain = (0, f"gate one\n...\n{CENSUS}\nthe deletion list follows\n  cost 40 s\n")
    _, printed = run_all(tmp_path, capsys, stored(explain=explain))

    row = next(one for one in rows_of(printed) if one["label"].startswith("census"))
    assert row["detail"].startswith("0 unclassified")


def test_one_unclassified_target_is_a_red_census(tmp_path: Path, capsys) -> None:
    """The last number in the census is the drift; a target nobody decided is not a pass."""
    drift = CENSUS.replace("0 unclassified", "1 unclassified")
    _, printed = run_all(tmp_path, capsys, stored(explain=(0, drift + "\n")))

    row = next(one for one in rows_of(printed) if one["label"].startswith("census"))
    assert row["status"] == "RED"
    assert "1 unclassified" in printed


def test_nothing_changed_against_the_base_is_named_vacuous(tmp_path: Path, capsys) -> None:
    """A sha equal to the base measures an empty set: green, and useless without the warning."""
    code, printed = run_all(
        tmp_path, capsys, stored(), select=selected(tmp_path, python=(), tests=())
    )

    assert code == 0
    assert "VACUOUS:" in printed
    assert "origin/main" in printed.split("VACUOUS:")[1]


def test_the_tree_cost_is_printed_with_the_table(tmp_path: Path, capsys) -> None:
    """A 2.3 s tree and a 1.1 s sync that nobody sees is a cost nobody budgets for."""
    _, printed = run_all(tmp_path, capsys, stored())

    header = printed.splitlines()[0]
    assert "abc1234d" in header
    assert "2.3 s" in header and "1.1 s" in header


def test_the_full_output_of_every_proof_is_kept_beside_the_quoted_line(
    tmp_path: Path, capsys
) -> None:
    """The row quotes one line; the file keeps the other 400, so a red can be read after the run."""
    red = "header\n" + "x" * 400 + "\nFAILED backend/tests/test_x.py::test_y - boom\ntail\n"
    run_all(tmp_path, capsys, stored(pytest=(1, red)))

    kept = sorted((tmp_path / "logs").glob("*.log"))
    assert [one.name for one in kept if "pytest" in one.name], "one log per proof"
    said = next(one for one in kept if "pytest" in one.name).read_text(encoding="utf-8")
    assert "x" * 400 in said, "the row's one line is a quote of this file, not a replacement"


def _repo(tmp_path: Path) -> Path:
    """A git repository with one commit: `git diff` and `worktree add` need a HEAD."""
    git = shutil.which("git") or "git"
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run((git, "init", "-q"), cwd=repo, check=True, capture_output=True)  # noqa: S603
    for key, value in (("user.email", "lane@example.invalid"), ("user.name", "lane")):
        subprocess.run(  # noqa: S603
            (git, "config", key, value), cwd=repo, check=True, capture_output=True
        )
    (repo / "a.py").write_text("one\n", encoding="utf-8")
    git_commit(repo, "first")
    return repo


def git_commit(repo: Path, message: str) -> None:
    git = shutil.which("git") or "git"
    for command in (("add", "-A"), ("commit", "-qm", message)):
        subprocess.run((git, *command), cwd=repo, check=True, capture_output=True)  # noqa: S603


def rows_of(printed: str) -> list[re.Match]:
    return [match for line in printed.splitlines() if (match := ROW.match(line))]


def test_the_real_tree_is_at_the_sha_and_is_gone_afterwards(tmp_path: Path) -> None:
    """The tree must be *at the sha*: the difference between this and `make verify-fast`."""
    repo = _repo(tmp_path)
    git = shutil.which("git") or "git"
    (repo / "a.py").write_text("two\n", encoding="utf-8")
    git_commit(repo, "second")
    sha = subprocess.run(  # noqa: S603
        (git, "rev-parse", "HEAD"), cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()

    made = verify_commit.prepare_tree(sha, run=verify_commit.proc.run, root=repo)
    try:
        assert (
            subprocess.run(  # noqa: S603
                (git, "rev-parse", "HEAD"),
                cwd=made.path,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            == sha
        )
        assert (made.path / "a.py").read_text(encoding="utf-8") == "two\n"
        assert made.made >= 0 and made.synced >= 0
    finally:
        verify_commit.drop_tree(made, root=repo)
    assert not made.path.exists(), "a proof tree is disposable: it is removed in a finally"
