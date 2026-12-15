"""`make quick` and its selector: the four stages, the edge, and the words each absence gets.

The gate this file guards is a *page*, so the assertions are about what it says and what it
refuses to say. Three of them are the failure modes the brief paid for:

* a red is **named** by its candidate, not summarised as "shape: red" - a lane that has to run the
  node by hand to learn which scan failed has paid twice;
* `affected: unknown (<file> - no run executed it)` is printed **per file**, because the one thing
  a coverage reader must never do is answer "no tests" when the truth is "nobody measured";
* the manifest fallback says `from the manifest (N), not from the lake (0 covered)` - a fallback
  that reads like a measurement is the defect `docs/testing-visibility.md` exists to name.

`test_a_stage_that_cannot_measure_is_exit_2` is the third exit code, and it is the one a happy-path
test always forgets: `make quick` may not read "budget exhausted" as green.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import quick  # noqa: E402  # pyrefly: ignore[missing-import]
import quick_affected as qa  # noqa: E402  # pyrefly: ignore[missing-import]
from core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_four_stages_are_declared_with_promises_that_fit_the_claim() -> None:
    """60 s is a sum of four promises, not a hope: a stage added without a promise is unmeasured."""
    assert set(quick.STAGE_BUDGET) == {"shape", "static", "sizes", "affected"}
    assert sum(quick.STAGE_BUDGET.values()) <= 60.0


def test_every_candidate_is_named_and_carries_a_measurement() -> None:
    """A candidate with no seconds cannot be included-or-excluded honestly."""
    for candidate in (*quick.CANDIDATES, *quick.EXCLUDED):
        assert candidate.seconds > 0, candidate.name
        assert candidate.where, f"{candidate.name} has a cost with no sha, so it is about nothing"


def test_only_candidates_under_the_budget_are_in_the_daily_set() -> None:
    """The include rule, as a fact about the table rather than a promise about a run."""
    assert [c for c in quick.CANDIDATES if c.seconds >= quick.SHAPE_BUDGET] == []


def test_an_excluded_candidate_is_over_the_budget_and_says_why() -> None:
    """The complement: an exclusion under budget would be a gate quietly dropped."""
    for candidate in quick.EXCLUDED:
        assert candidate.seconds >= quick.SHAPE_BUDGET or candidate.why, candidate.name
        assert candidate.why, candidate.name


def test_an_exclusion_never_claims_a_budget_it_did_not_win() -> None:
    """`0.30 s > 5 s` was printed for one revision: a skip justified by a false inequality.

    An exclusion is "too slow" or it is "cannot answer here", and the line must say which. The
    assertion is on the emitted text, not on the code that emits it, because the defect was in the
    text and every helper read as correct.
    """
    for candidate in quick.EXCLUDED:
        line = quick.exclusion(candidate)
        if candidate.seconds >= quick.SHAPE_BUDGET:
            assert f"over the {quick.SHAPE_BUDGET:.0f} s budget" in line, line
        else:
            assert "over the" not in line, line
            assert "not the budget that excluded it" in line, line
        assert candidate.why in line, line


def test_a_red_stage_names_the_candidate_and_its_line() -> None:
    """A red that says only 'shape' costs a lane the walk back through eight nodes."""
    stage = quick.Stage("shape", 20.0)
    stage.reds.append("raw-runner - a raw `subprocess.run` under scripts/ (added: ['x.py'])")
    page = quick.render([stage], base="abc", seconds=1.25)
    assert "RED: raw-runner" in page
    assert "added: ['x.py']" in page


def test_a_skipped_stage_prints_its_reason_and_never_reads_green() -> None:
    stage = quick.Stage("static", 15.0)
    stage.skipped.append("static: skipped (no python file changed - the linters were not run)")
    page = quick.render([stage], base="abc", seconds=0.1)
    assert "skipped: static:" in page
    assert "no python file changed" in page


def test_a_stage_that_cannot_measure_is_exit_2(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unmeasurable is its own code: green would be a claim the run did not earn."""
    unmeasurable = quick.Stage("shape", 20.0)
    unmeasurable.unmeasurable = "shape: 20.0 s of 20 s spent before citations"
    monkeypatch.setattr(quick, "stage_shape", lambda **_kw: unmeasurable)
    monkeypatch.setattr(quick, "stage_static", lambda **_kw: quick.Stage("static", 15.0))
    monkeypatch.setattr(quick, "stage_sizes", lambda **_kw: quick.Stage("sizes", 8.0))
    monkeypatch.setattr(quick, "stage_affected", lambda **_kw: quick.Stage("affected", 15.0))
    assert quick.main(["--base", "HEAD"]) == 2


def test_a_red_stage_is_exit_1(monkeypatch: pytest.MonkeyPatch) -> None:
    red = quick.Stage("sizes", 8.0)
    red.reds.append("sizes - 1 over budget")
    monkeypatch.setattr(quick, "stage_shape", lambda **_kw: quick.Stage("shape", 20.0))
    monkeypatch.setattr(quick, "stage_static", lambda **_kw: quick.Stage("static", 15.0))
    monkeypatch.setattr(quick, "stage_sizes", lambda **_kw: red)
    monkeypatch.setattr(quick, "stage_affected", lambda **_kw: quick.Stage("affected", 15.0))
    assert quick.main(["--base", "HEAD"]) == 1


def test_a_clean_run_is_exit_0(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quick, "porcelain", lambda: [])
    for name in ("shape", "static", "sizes", "affected"):
        monkeypatch.setattr(
            quick, f"stage_{name}", lambda _n=name, **_kw: quick.Stage(_n, 1.0), raising=True
        )
    assert quick.main(["--base", "HEAD"]) == 0


def test_the_footer_names_what_quick_cannot_see() -> None:
    """The docstring and the footer are the only place a reader learns the limits."""
    for phrase in ("logic bug", "cross-cutting", "scripts/", "frontend type gate"):
        assert phrase in quick.FOOTER, phrase


def test_the_unknown_line_is_the_one_the_brief_specified() -> None:
    assert qa.unmeasured("backend/app/x.py") == (
        "affected: unknown (backend/app/x.py \u2014 no run executed it)"
    )


def test_changed_files_sees_an_untracked_file_against_a_base(tmp_path: Path) -> None:
    """`git diff` cannot see an untracked file, and a lane's newest work is exactly that."""
    from core import proc  # pyrefly: ignore[missing-import]

    repo = tmp_path / "repo"
    repo.mkdir()
    proc.run(["git", "init", "-q"], cwd=repo)
    (repo / "tracked.py").write_text("x = 1\n")
    proc.run(["git", "add", "tracked.py"], cwd=repo)
    proc.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "one"], cwd=repo)
    (repo / "new.py").write_text("y = 2\n")
    assert qa.changed_files(repo, "HEAD") == ["new.py"]


@pytest.fixture()
def seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real lake, with one run that executed `backend/app/x.py` and one test that owns it.

    The owning test file the fixture names is a **real path** (`scripts/tests/test_quick.py`),
    because the join now drops a node whose file is gone from the tree: a fixture that named a
    file that never existed would have to stub that check, and the stub would be the thing under
    test.

    The lake is genuine (`lake.connect` creates the schema) and only the *git* side is stubbed,
    because the question here is the join and the three words, not git: `blobs_at`, `merge_base`
    and `current_blob` are the three seams that would otherwise need a repository with history.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    (tmp_path / "runs").mkdir()
    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

    conn = lake.connect()
    conn.execute("INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('r1', 'runsha', false)")
    conn.execute(
        "INSERT INTO test_coverage (run_id, nodeid, source_file, runner) "
        "VALUES ('r1', 'scripts/tests/test_quick.py::one', 'backend/app/x.py', 'pytest')"
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file) "
        "VALUES ('r1', 'scripts/tests/test_quick.py::one', 'scripts/tests/test_quick.py')"
    )
    return tmp_path


def drive(monkeypatch: pytest.MonkeyPatch, *, now: str, start: str, seen: str) -> qa.Read:
    """`select` over the seeded lake, with the git side answering the three blobs."""
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["backend/app/x.py"])
    monkeypatch.setattr(qa, "merge_base", lambda *_a, **_kw: "basesha")
    monkeypatch.setattr(qa, "current_blob", lambda *_a, **_kw: now)
    monkeypatch.setattr(
        qa,
        "blobs_at",
        lambda _root, sha, paths: (
            dict.fromkeys(paths, seen) if sha == "runsha" else dict.fromkeys(paths, start)
        ),
    )
    return qa.select(REPO, base="basesha")


def test_a_run_that_saw_the_bytes_the_change_starts_from_is_an_edge(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factor one: the run predates the edit and executed the version being edited."""
    read = drive(monkeypatch, now="blob-of-my-edit", start="blob-at-base", seen="blob-at-base")
    assert read.nodeids == ["scripts/tests/test_quick.py::one"], read.lines
    assert "the bytes this change starts from" in "\n".join(read.lines)


def test_a_run_that_saw_these_exact_bytes_is_an_edge(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factor two: the run already executed this content, which is the strongest evidence."""
    read = drive(monkeypatch, now="blob-of-my-edit", start="blob-at-base", seen="blob-of-my-edit")
    assert read.nodeids == ["scripts/tests/test_quick.py::one"], read.lines
    assert "this content" in "\n".join(read.lines)


def test_a_run_that_saw_another_content_is_stale_and_is_not_selected(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Factor three: content in neither side of the diff proves nothing about this diff."""
    read = drive(monkeypatch, now="blob-of-my-edit", start="blob-at-base", seen="someone-elses")
    assert read.nodeids == [], read.lines
    assert any("affected: stale" in line for line in read.lines), read.lines


def test_a_file_no_run_executed_is_unknown_and_never_a_zero(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one thing a coverage reader must not do: answer 'no tests' for 'not measured'."""
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["scripts/quick.py"])
    read = qa.select(REPO, base="basesha")
    assert "affected: unknown (scripts/quick.py \u2014 no run executed it)" in read.lines


def test_no_edge_anywhere_falls_back_to_the_manifest_and_says_so(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fallback that reads like a measurement is the defect this page exists to name."""
    read = qa.select(REPO, base="basesha", changed=["scripts/quick.py"])
    joined = "\n".join(read.lines)
    assert "from the manifest" in joined
    assert "not from the lake (0 covered)" in joined
    assert read.source == "manifest"


def test_the_entry_point_imports_as_a_child_the_way_make_invokes_it() -> None:
    """`make quick` runs `uv run python scripts/quick.py` -- a child with no sys.path from us.

    Everything above imports the module **inside pytest**, where the repo root is already on
    `sys.path` (conftest, and the `sys.path.insert` at the top of this file). That is not the
    tree `make quick` runs on: on the merged head `harness/core/proc.py` does
    `from harness.core.ran import ...`, so a script that puts only `harness/` on its path dies in
    `core.proc` with `ModuleNotFoundError: No module named 'harness'` -- measured, `make quick`
    at `9304307f9` printed exactly that and exited 1 while all 17 tests here were green.
    """
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    ran = proc.run([sys.executable, str(SCRIPTS / "quick.py"), "--help"], cwd=REPO, env=env)
    assert ran.code == 0, f"quick.py as a child: rc {ran.code}\n{ran.stderr}"
    assert "usage" in str(ran.stdout).lower()


def test_a_node_whose_test_file_is_gone_is_dropped_and_named(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deleted test keeps its lake rows, and pytest refuses the path the join hands it.

    Measured at the merged head (`9304307f9`): `make quick` printed
    `affected - ERROR: file or directory not found: scripts/tests/test_who.py`. The node was a
    real edge from a real run; the *file* had been deleted on the way to `land/final3`. A page
    that passes it to pytest turns a defect in the lake into a red a lane must attribute, so the
    node is dropped **by name** -- the same rule as an unmeasured file, which is `unknown`.
    """
    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

    assert not (REPO / "scripts/tests/test_who.py").exists()
    conn = lake.connect()
    conn.execute(
        "INSERT INTO test_coverage (run_id, nodeid, source_file, runner) "
        "VALUES ('r1', 'scripts/tests/test_who.py::one', 'backend/app/x.py', 'pytest')"
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file) "
        "VALUES ('r1', 'scripts/tests/test_who.py::one', 'scripts/tests/test_who.py')"
    )
    conn.close()

    read = drive(monkeypatch, now="blob-of-my-edit", start="blob-at-base", seen="blob-at-base")
    joined = "\n".join(read.lines)
    assert read.nodeids == ["scripts/tests/test_quick.py::one"], read.lines
    assert "gone from the tree" in joined, read.lines
    assert "scripts/tests/test_who.py" in joined, read.lines


#: `make verify-static FILES=scripts/_lq_probe.py`, verbatim except the recipe echo line (the
#: `uv run ruff check <file> && ...` that make prints), which is elided to stay under the line
#: budget and which the parser never reads. Every other line is the tool's own output, from a
#: file whose only defect is one unused import -- and the only line `last_line` picks out of it
#: is `make: *** [verify-static] Error 1`, which names no file and no rule.
STATIC_RED = """\
verify-static (scoped): 1 file(s); sizes for the files you changed: make check-sizes-changed
uv run ruff check <file> && uv run ruff format --check <file> && uv run pyrefly check <file> ...
F401 [*] `os` imported but unused
 --> scripts/_lq_probe.py:2:8
  |
1 | # Planted red for the static stage: an unused import ruff refuses.
2 | import os
  |        ^^
help: Remove unused import: `os`
  |
1 | # Planted red for the static stage: an unused import ruff refuses.
  - import os
  |

Found 1 error.
[*] 1 fixable with the `--fix` option.
make: *** [verify-static] Error 1
"""


def test_a_static_red_names_the_rule_and_the_file_not_the_recipe() -> None:
    """The red is the linter's, named; `make`'s exit line is a recipe's and names nothing.

    Measured at the merged head (`9304307f9`): `make quick` printed
    `RED: static — make[1]: *** [verify-static] Error 1`, so a lane had to re-run the node by
    hand to learn that a single unused import was the whole cost of the 15 s stage.
    """
    cause = quick.static_cause(STATIC_RED)
    assert "F401" in cause, cause
    assert "scripts/_lq_probe.py:2" in cause, cause
    assert "make:" not in cause, cause


def test_a_static_red_with_no_location_is_never_a_blank_line() -> None:
    """When the tool speaks only in prose, the prose is the answer -- never `make`'s exit code."""
    assert quick.static_cause("Would reformat: scripts/x.py\nmake: *** [x] Error 1") == (
        "Would reformat: scripts/x.py"
    )
    assert quick.static_cause("") == ""
    # pyrefly: the rule is prose on the line above the location, and prose is the answer
    pyrefly = (
        "ERROR Returned type `str` is not assignable to declared return type\n"
        "   --> backend/app/curated/contracts/facts.py:574:12\n"
    )
    assert quick.static_cause(pyrefly).startswith("ERROR Returned type"), quick.static_cause(
        pyrefly
    )


def test_the_manifest_fallback_is_not_handed_a_deleted_test_file(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`verdict.tests_that_reach` requires a changed test file **even when the change deleted it**.

    Measured at the merged head (`9304307f9`): no lake edge anywhere, so `make quick` fell back to
    the manifest with 346 node(s), and `scripts/tests/test_who.py` -- a deleted file, required
    because its name starts with `test_` -- was one of them. pytest answered `ERROR: file or
    directory not found: scripts/tests/test_who.py`, and the page's red was a defect in the data.
    A file the tree does not have is not a test to run, and the drop is named.
    """
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["scripts/tests/test_who.py"])
    read = qa.select(REPO, base="basesha")
    assert read.source == "manifest", read.lines
    assert "scripts/tests/test_who.py" not in read.nodeids, read.lines
    assert any("gone from the tree" in line for line in read.lines), read.lines


def test_a_killed_affected_run_is_a_measurement_and_never_a_blank_red() -> None:
    """`proc.TIMEOUT` carries no output, so `last_line` is `""` and the page printed `RED: - `.

    Measured at the merged head (`9304307f9`): 345 node(s) selected, 40 after the cap, killed at
    the stage's 15 s budget -- and the red line was `RED: affected - ` with nothing after the
    dash. A kill is a number; the page has to say which number.
    """
    killed = quick.affected_cause(proc.TIMEOUT, "", selected=40, budget=15.0)
    assert killed.strip(), killed
    assert "40" in killed, killed
    assert "15 s timeout" in killed, killed
    assert quick.affected_cause(1, "1 failed in 0.4s\n", selected=4, budget=15.0) == (
        "1 failed in 0.4s"
    )
    assert quick.affected_cause(9, "", selected=1, budget=15.0).strip(), "an empty red is the bug"


def test_a_deleted_python_file_is_not_handed_to_the_linters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A file deleted against the base is in `changed`, and ruff answers `E902` for it.

    Measured on the clean merged tree: `RED: static \u2014 E902 No such file or directory (os error
    2) -> `scripts/tests/test_who.py`:1` \u2014 a red for a *deletion*, which is not a lint
    defect and which costs a lane the whole stage to attribute. `static_cause` named it (that is
    the fix working); the file still should not be there.
    """
    seen: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        seen.append(argv)
        return 0, ""

    monkeypatch.setattr(quick, "sh", fake_sh)
    stage = quick.stage_static(files=["scripts/quick.py", "scripts/tests/test_who.py"])
    linted = seen[0][seen[0].index("verify-static") + 1]
    assert "test_who.py" not in linted, linted
    assert "scripts/quick.py" in linted, linted
    assert any("not in the tree" in line for line in stage.skipped), stage.skipped
    assert not stage.reds, stage.reds
