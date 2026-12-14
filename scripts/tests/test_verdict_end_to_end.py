"""The merge gate end to end: a fed lake, a scratch git tree, and the real exit code.

S2b transplanted today's gate into twenty revisions `origin/main` had already accepted and got
zero SAFE, for two reasons this file tests: no revision had a recorded run (B1), and a change
touching no file the size gate measures hit the vacuity clause before the lake clause (B2). One
stub only -- `static_delta`'s output is replayed green, because the tool shells into
`uv --project` against the real tree and its reader is tested over recorded output in
`scripts/tests/test_verdict_sources.py`.

ADR-0194's falsifier pair lives here too: a docs-only change is SAFE and says why, and the same
tree plus one `backend/app` line goes back to UNKNOWN.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict  # noqa: E402  # pyrefly: ignore[missing-import]
import verify_tally  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - the one runner

# `harness/bin` is appended, never inserted: `harness/` is a namespace package and
# `harness/bin/harness.py` would shadow it for `verdict`'s own `harness.core` import.
sys.path.append(str(SCRIPTS.parent / "harness" / "bin"))
from tdt_test_visibility import lake  # noqa: E402  # pyrefly: ignore[missing-import]

# --- end to end: SAFE on a fed lake, for every shape that ran vacuous (ADR-0194) ----------
#
# S2b could not produce one SAFE row in twenty, for two reasons, and this tests both. B1: no
# revision of main has a recorded run, so the lake was empty and the gate was right to refuse.
# B2: a change touching no file the size gate measures hit the vacuity clause *before* the lake
# clause, so five of the twenty were unpassable by construction. Here the lake is fed and the
# clauses run for real -- `main` -> `gather` -> the readers -> the lake join -> `decide` ->
# render -> exit code -- over a real git tree, a real `check_sizes` run and a real duckdb lake
# file. One stub only: `static_delta`'s output is replayed green, because the tool shells into
# `uv --project` against the real tree and its reader is already tested over recorded output.
#
# FALSIFIER: restore the vacuity clause in `decide` and every docs-only case below answers
# UNKNOWN, so the first assertion fails. Measured before the fix: `'SAFE' == 'UNKNOWN'`.


def _git(repo: Path, *args: str) -> str:
    """One git command in a scratch tree, its stdout -- the same helper the join tests use."""
    done = proc.run(("git", *args), cwd=repo)
    assert done.code == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


GREEN_STATIC = (
    "ruff: 0 introduced, 0 pre-existing, 0 fixed (ruff check exit 0)\n"
    "format: 0 introduced, 0 pre-existing, 0 fixed (ruff format check exit 0)\n"
    "pyrefly: 0 introduced, 0 pre-existing, 0 fixed (pyrefly exit 0)\n"
    "sizes: 0 introduced, 0 pre-existing, 0 fixed (check_sizes exit 0)\n"
)


#: The real ownership pass, before the fixture points its default root at a scratch tree
#: (`owners_of` binds `root=ROOT` at definition time, so a patched module global is not enough).
#: `test_files` is the same seam and the same trap: it binds `root=ROOT` too, so without it the
#: manifest is this checkout's 698 files while `owners_of` reads the scratch tree -- and the first
#: file the checkout has and the tree does not (`backend/tests/test_account.py`) is a
#: FileNotFoundError from a fixture disagreement, not a verdict.
real_tests_for = verify_tally.tests_for
real_owners_of = verify_tally.owners_of
real_test_files = verify_tally.test_files


def a_gate_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A scratch git repository, wired in as every root the verdict reads from.

    `ROOT` and `BUDGETS` are module globals in `check_sizes` and `ROOT` is one in
    `verify_tally`, so pointing them at the scratch tree makes the size gate and the ownership
    pass run for real here (the same seam scripts/tests/test_check_sizes.py uses). The lake is
    a file under `TDT_VISIBILITY_HOME`, which is what `verdict.open_lake` reads.
    """
    repo = tmp_path / "gate"
    (repo / "scripts").mkdir(parents=True)
    for line in (
        ("init", "-q", "-b", "main"),
        ("config", "user.email", "lane@example.com"),
        ("config", "user.name", "lane"),
        ("config", "commit.gpgsign", "false"),
    ):
        _git(repo, *line)
    (repo / "scripts" / "escalation_paths.json").write_text('{"families": []}\n')
    (repo / "notes.md").write_text("start\n")
    # One test file of the fast gate's manifest, because a run counts as suite evidence only
    # when it executed one (`read_lake`): without it every case here would answer "only a
    # smoke run", which is the lake's rule and not the question these tests ask.
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "backend" / "tests" / "test_notes.py").write_text(
        "def test_notes() -> None:\n    assert True\n"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "the tree the change is made in")

    monkeypatch.setattr(verdict, "repo_root", lambda: repo)
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    monkeypatch.setattr(verify_tally, "ROOT", repo)
    monkeypatch.setattr(verify_tally, "test_files", lambda **_: real_test_files(root=repo))
    monkeypatch.setattr(
        verify_tally,
        "tests_for",
        lambda paths, files, **_: real_tests_for(paths, files, root=repo),
    )
    monkeypatch.setattr(
        verify_tally,
        "owners_of",
        lambda modules, files, **_: real_owners_of(modules, files, root=repo),
    )
    monkeypatch.setattr(verdict, "gate", a_gate)
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "runs"))
    return repo


def a_gate(argv: Sequence[str], timeout: float) -> tuple[int, str]:
    """The two deterministic gates, minus one subprocess: `static_delta` replays green.

    The size gate runs for real, in the scratch tree, so a case that claims "nothing in scope
    to check" is measured by the tool that says so rather than by a fixture of its words.
    """
    if argv[0].endswith("static_delta.py"):
        return 0, GREEN_STATIC
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = check_sizes.main(list(argv[1:]))
    return code, buffer.getvalue()


def feed_the_lake(sha: str, tested: Sequence[str] = ()) -> None:
    """One clean `verify-fast` run at `sha` that executed `tested`: the row the join reads."""
    conn = lake.connect()  # a writable connect creates the schema, under TDT_VISIBILITY_HOME
    now = datetime.datetime(2026, 12, 14, 12, 0, 0)
    conn.execute(
        "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ["r1", now, now, "verify-fast", 0, "green", len(tested), 0, 0, 0, "gate"],
    )
    conn.execute(
        "INSERT INTO git_snapshots VALUES (?,?,?,?,?,?)",
        ["r1", sha, "main", False, "the change the run measured", now],
    )
    for one in tested:
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
            " signature, total_ms) VALUES (?,?,?,?,?,?,?,?)",
            ["r1", f"{one}::test_it", one, 1, "passed", None, "", 1],
        )
    conn.close()


def a_change(
    repo: Path, *, write: Mapping[str, str] | None = None, delete: Sequence[str] = ()
) -> str:
    """Commit one change to the scratch tree and answer the ref it should be judged against."""
    for rel, text in (write or {}).items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    for rel in delete:
        _git(repo, "rm", "-q", rel)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "the change under test")
    return _git(repo, "rev-parse", "HEAD")


def test_a_clean_code_change_on_a_fed_lake_is_safe_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The state S2b could not produce: every clause fed, so the answer is SAFE and exit 0.

    The run executed the module's owner test at the tree's own content, the size gate measured
    a file, `static_delta` introduced nothing, and there is no gap to report. If any clause
    were unfed this would be UNKNOWN -- which is the point of the fixture, not a detail of it.
    """
    repo = a_gate_tree(tmp_path, monkeypatch)
    base = _git(repo, "rev-parse", "HEAD")
    (repo / "backend" / "tests").mkdir(parents=True, exist_ok=True)
    head = a_change(
        repo,
        write={
            "backend/app/service.py": "def run() -> int:\n    return 1\n",
            "backend/tests/test_service.py": "from app.service import run\n",
        },
    )
    feed_the_lake(head, ("backend/tests/test_service.py",))

    code = verdict.main(["--base", base])
    drawn = capsys.readouterr().out

    assert drawn.splitlines()[0].startswith("VERDICT: SAFE TO MERGE"), drawn.splitlines()[0]
    # The line grew the base it answered against (`base <sha> (given by --base)`) when a base
    # could come from the claim, the flag or the default: the pin that ended at the verdict word
    # had been passing only because the FileNotFoundError above reached it first.
    assert base[:8] in drawn.splitlines()[0], drawn.splitlines()[0]
    assert "nothing in scope to check" not in drawn, "this change was measured"
    assert code == 0


@pytest.mark.parametrize(
    ("shape", "write", "delete"),
    (
        (".gitignore + a deleted PNG", {".gitignore": "*.log\n"}, ("docs/old.png",)),
        ("a workflow YAML", {".github/workflows/ci.yml": "on: push\n"}, ()),
        ("a Dockerfile", {"Dockerfile": "FROM python:3.12\n"}, ()),
        ("a deletion-only change", {}, ("backend/app/dead.py",)),
        ("a tracker .md", {"docs/HANDOFF.md": "# next\n"}, ()),
    ),
)
def test_every_vacuous_shape_inherits_safe_and_says_nothing_was_in_scope(
    shape: str,
    write: Mapping[str, str],
    delete: Sequence[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The five shapes S2b found, each measured by the real size gate: every one is SAFE.

    All five share one fact -- no changed file is one the size gate measures -- and the
    deletion-only case reaches it through a different door (`changed_files` filters
    `--diff-filter=ACMR`, so a deleted file never arrives at all). Each case asserts the
    measured vacuous line is the size gate's own, so the fixture cannot pass by pretending.
    """
    repo = a_gate_tree(tmp_path, monkeypatch)
    if delete:
        (repo / delete[0]).parent.mkdir(parents=True, exist_ok=True)
        (repo / delete[0]).write_text("x = 1\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "the file the change removes")
    base = _git(repo, "rev-parse", "HEAD")
    head = a_change(repo, write=write, delete=delete)
    feed_the_lake(head, ("backend/tests/test_notes.py",))

    code = verdict.main(["--base", base])
    drawn = capsys.readouterr().out

    assert drawn.splitlines()[0].startswith("VERDICT: SAFE TO MERGE"), (
        f"{shape}: {drawn.splitlines()[0]}"
    )
    first = drawn.splitlines()[0]
    assert "nothing in scope to check" in first, first
    assert "measured nothing" in first, first
    assert "VACUOUS" in drawn, "the measurement is reported, not hidden"
    assert code == 0


def test_a_module_no_test_names_is_unknown_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Absence on a fed lake: the answer is UNKNOWN, with the remedy, and it is exit 2.

    The lake holds a run that measured this tree, so this is the real absence case rather
    than an empty lake -- and it still may not block: nothing ran and failed, and the module
    has no test that could. ADR-0194's first clause, through the whole pipeline.
    """
    repo = a_gate_tree(tmp_path, monkeypatch)
    base = _git(repo, "rev-parse", "HEAD")
    head = a_change(repo, write={"backend/app/service.py": "def run() -> int:\n    return 1\n"})
    feed_the_lake(head, ("backend/tests/test_notes.py",))

    code = verdict.main(["--base", base])
    drawn = capsys.readouterr().out

    assert code == 2, "unmeasurable is the observer's 2, never 1 and never 0"
    assert drawn.splitlines()[0].startswith("VERDICT: UNKNOWN: "), drawn.splitlines()[0]
    assert "write a test that names it" in drawn
    assert "backend/app/service.py" in drawn


# --- the falsifier pair for clause 1's vacuity, with NO lake at all ------------------------
#
# The most frequent change class in this repo is docs: the last three commits on the branch
# were an ADR and its page. Such a change has zero modules, so "does every module this change
# touches have an executed owner test" is satisfied by there being none -- it is not evidence
# that is missing. The pair below is the predicate and its counterexample: remove the docs
# class and one `backend/app` line arrives, and the answer must go back to UNKNOWN.


def test_a_docs_only_change_with_no_lake_is_safe_and_prints_the_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Zero modules touched: the lake question is vacuous, not unanswered -- SAFE, exit 0.

    Measured shape (docs lane, this branch): a four-file Markdown/HTML diff answered
    `UNKNOWN: check-sizes ran vacuous`, exit 2, so a doc author was told their page was
    unmeasurable. `sizes nothing in scope` and `0 modules touched` are the *same* fact from
    two sides, and neither is absence of evidence (ADR-0194).
    """
    repo = a_gate_tree(tmp_path, monkeypatch)
    base = _git(repo, "rev-parse", "HEAD")
    a_change(
        repo,
        write={
            "docs/adr/0200-a-doc.md": "# a decision\n",
            "docs/page.html": "<p>a page</p>\n",
            "scripts/config.json": "{}\n",
            ".github/workflows/ci.yml": "on: push\n",
        },
    )

    code = verdict.main(["--base", base])
    drawn = capsys.readouterr().out

    assert drawn.splitlines()[0].startswith("VERDICT: SAFE TO MERGE"), drawn.splitlines()[0]
    assert "0 modules touched (docs/config only)" in drawn
    assert "nothing in scope to check" in drawn
    assert code == 0


def test_one_module_beside_the_docs_keeps_the_answer_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The counterexample: the same change plus one `backend/app` line, and no run recorded.

    A module this change touches has an owner-test question, no run measured its content, so
    the answer is UNKNOWN and exit 2. If the docs predicate were written as "no run, so
    nothing to ask", this is the case that would read SAFE and merge an untested module.
    """
    repo = a_gate_tree(tmp_path, monkeypatch)
    base = _git(repo, "rev-parse", "HEAD")
    a_change(
        repo,
        write={
            "docs/adr/0200-a-doc.md": "# a decision\n",
            "backend/app/service.py": "def run() -> int:\n    return 1\n",
        },
    )

    code = verdict.main(["--base", base])
    drawn = capsys.readouterr().out

    assert drawn.splitlines()[0].startswith("VERDICT: UNKNOWN: "), drawn.splitlines()[0]
    assert "0 modules touched" not in drawn
    assert code == 2, "unmeasurable is 2, and NOT SAFE's 1 would be a different claim"


def test_the_make_target_prints_the_tools_own_code_on_its_last_line() -> None:
    """`make` returns 2 for any failed recipe, so the recipe must carry the tool's code.

    The mechanical fact ADR-0194 records: `make verdict` exits 2 whether the gate answered
    NOT SAFE (1) or UNKNOWN (2), and a lane writing `if make verdict; then` cannot tell them
    apart. The recipe therefore keeps the child's code, echoes it as its last line -- to
    stderr, so `ARGS=--json` stays parseable -- and exits with it.
    """
    lines = (SCRIPTS.parent / "Makefile").read_text(encoding="utf-8").splitlines()
    target = lines.index("verdict:")
    recipe: list[str] = []
    for line in lines[target + 1 :]:
        if not line.startswith("\t"):
            break
        recipe.append(line)

    assert len(recipe) == 1, "one recipe line, so nothing can print after the code"
    assert "rc=$$?" in recipe[0], "the child's code is captured, not make's"
    assert 'echo "verdict: exit $$rc' in recipe[0], "the code is printed, not only exited with"
    assert ">&2" in recipe[0], "stderr: stdout belongs to the block and to --json"
    assert recipe[0].rstrip().endswith("exit $$rc"), "the code is also the target's own exit"
