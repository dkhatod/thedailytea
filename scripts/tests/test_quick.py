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


def test_the_first_line_carries_the_verdict_and_its_reason() -> None:
    """An exit code is never read alone: the page's own code and its cause are line 1.

    Measured cost of the old shape (`make quick` on `lane/quick-honest` @ `21d9bc448`): the
    page ended `quick: exit 2 — unmeasurable` and the Makefile then printed
    `2 = dirty tree` — a legend that was never true of this tool — so the one line a lane sees
    first named a cause the run had not measured. The state belongs at the altitude a lane
    reads, and the reason with it.
    """
    stage = quick.Stage("affected", 15.0)
    stage.unmeasurable = "affected: 47.9 s in the lake vs 13.3 s left — the clock stopped it"
    first = quick.render([stage], base="abc", seconds=8.3).splitlines()[0]
    assert first.startswith("quick: base abc · 1 stages · 8.3 s · exit 2"), first
    assert "cannot be trusted" in first, first
    assert "47.9 s in the lake" in first, first

    quiet = quick.render([quick.Stage("static", 1.0)], base="abc", seconds=1.0).splitlines()[0]
    assert quiet.endswith("exit 0 — green"), quiet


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


# ------------------------------------------- the row a lane reads: the cut and the order (§81)
#
# `rev2-quick` measured the `affected` stage at the merged head: **345 node(s) selected, 40 run**,
# and the row a lane reads carried neither number and not the order the 40 were taken in. The two
# owner rulings this section pins are (1) the row says `partial 40/345` (or `full N/N`, or
# `partial 12/40 (time)` when the cut is the clock) and (2) the sample is ordered by likelihood of
# failing -- recent red first, then the owning file's last red, then alphabetical -- and says so
# on the same row (`ordered: recent-red`).


def _row(page: str, name: str) -> str:
    """The stage's own row: the only line of the page a lane reads for its state."""
    for line in page.splitlines():
        if line.startswith(f"  {name}"):
            return line
    raise AssertionError(f"no {name} row in:\n{page}")


def test_the_affected_row_says_how_much_of_the_selection_it_ran() -> None:
    stage = quick.Stage("affected", 15.0)
    stage.sample = "partial 40/346"
    stage.rule = "recent-red"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "partial 40/346" in row, row
    assert "ordered: recent-red" in row, row


def test_a_sample_nothing_cut_reads_full_and_still_names_its_order() -> None:
    stage = quick.Stage("affected", 9.0)
    stage.sample = "full 345/345"
    stage.rule = "alphabetical"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "full 345/345" in row, row
    assert "ordered: alphabetical" in row, row


def test_a_stage_with_no_sample_gains_no_facet() -> None:
    """`static` and `sizes` have no sample: their row must stay byte-identical to today's."""
    stage = quick.Stage("static", 15.0, 0.9)
    row = _row(quick.render([stage], base="abc", seconds=1.0), "static")
    assert "partial" not in row and "ordered" not in row, row
    assert row == f"  {'static':<8}{0.9:>6.1f} s  of {15.0:>4.0f} s{'':<14} green", row


def test_the_facet_names_the_time_cut_in_the_capped_sample() -> None:
    """Two denominators, because they are two different facts.

    `partial 12/40 (time)` says the *clock* stopped the sample 12 into the 40 the cap allowed;
    `partial 40/345` says the cap stopped it 40 into the 345 the lake selected. A page that named
    only one of them would be answering a question nobody asked.
    """
    assert quick.sample_facet(selected=346, capped=40, ran=12) == "partial 12/40 (time)"
    assert quick.sample_facet(selected=346, capped=40, ran=40) == "partial 40/346"
    assert quick.sample_facet(selected=346, capped=346, ran=346) == "full 346/346"
    assert quick.sample_facet(selected=0, capped=0, ran=0) == ""


def test_the_prefix_is_the_head_of_the_order_that_fits_the_clock() -> None:
    """The head, never a cheaper node further down: the order *is* the likelihood."""
    costs = {"a": 3.0, "b": 3.0, "c": 3.0}
    assert quick.time_prefix(["a", "b", "c"], costs, budget=7.0) == ["a", "b"]
    assert quick.time_prefix(["a", "b", "c"], costs, budget=0.5) == []
    assert quick.time_prefix(["a", "b", "c"], costs, budget=9.0) == ["a", "b", "c"]


def test_an_unmeasured_cost_is_not_a_guess_so_the_whole_sample_runs() -> None:
    """A zero for 'not measured' is the most expensive guess in this stage: it reads as free."""
    assert quick.time_prefix(["a", "b"], {}, budget=1.0) == ["a", "b"]
    # Fewer than half the sample carries a lake row: an estimate over a minority is not one.
    assert quick.time_prefix(["a", "b", "c"], {"a": 99.0}, budget=1.0) == ["a", "b", "c"]


def test_a_stage_the_clock_cut_names_the_time_and_the_number_the_clock_allowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nodes = [f"backend/tests/test_n{index:02d}.py" for index in range(40)]
    read = qa.Read(nodeids=nodes, total=346, rule="recent-red")
    read.seconds = dict.fromkeys(nodes, 1.3)
    monkeypatch.setattr(qa, "select", lambda *_a, **_kw: read)
    monkeypatch.setattr(quick, "STARTUP_S", 3.0)
    ran: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        ran.append(argv)
        return 0, "9 passed in 8.0s\n"

    monkeypatch.setattr(quick, "sh", fake_sh)
    stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
    assert stage.sample == "partial 9/40 (time)", stage.sample
    assert stage.rule == "recent-red", stage.rule
    assert len([one for one in ran[0] if one.startswith("backend/tests/")]) == 9, ran[0]
    assert "ordered: recent-red" in _row(quick.render([stage], base="x", seconds=1.0), "affected")


def test_a_sample_that_cannot_fit_is_not_measured_and_never_a_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LAW-QUEUE 59: `ops` already treats a timeout as `NOT MEASURED`, never red.

    Measured at `cdeefdeb0`: the cap took 40 whole test files from 346, the head of any order is
    `backend/tests/test_curated_breaks.py` at 106 s in the lake, and the child died at 13 s with
    every stream discarded. The stage burned its budget and counted a red for a tree that has no
    defect -- a red that teaches a lane to skip the gate.
    """
    nodes = ["backend/tests/test_big.py", "backend/tests/test_small.py"]
    read = qa.Read(nodeids=nodes, total=346, rule="recent-red")
    read.seconds = {"backend/tests/test_big.py": 106.0}
    monkeypatch.setattr(qa, "select", lambda *_a, **_kw: read)
    monkeypatch.setattr(quick, "STARTUP_S", 3.0)
    ran: list[list[str]] = []
    monkeypatch.setattr(quick, "sh", lambda argv, *, timeout=None: (ran.append(argv), (0, ""))[1])
    stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
    assert stage.sample == "partial 0/2 (time)", stage.sample
    assert not stage.reds, stage.reds
    assert stage.unmeasurable, "a sample the clock refused must not read green"
    assert not ran, "nothing is run when the lake already says it cannot fit"
    assert "make test-visible" in "\n".join(stage.detail), stage.detail


def test_a_stage_that_could_not_measure_never_reads_green_on_its_row() -> None:
    """The exit code said 2 and the row said `green`: the row is the altitude a lane reads."""
    stage = quick.Stage("affected", 1.0)
    stage.sample = "partial 0/40 (time)"
    stage.unmeasurable = "affected: the clock, not the cap, is what stopped this sample"
    row = _row(quick.render([stage], base="abc", seconds=1.0), "affected")
    assert "NOT MEASURED" in row, row
    assert "green" not in row, row


# ------------------------------------------------------------------ the order (§81, part two)


@pytest.fixture()
def known_reds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real lake with a *known* failure order: `r1` oldest, `r2` middle, `r3` latest.

    The alphabet contradicts the answer on purpose: `test_check_sizes.py::test_other_file` sorts
    before every `test_quick.py::…` node and has never failed, so an alphabetical selector puts it
    **first** and an honest one puts `test_failed_last` first. Two nodes never fail themselves and
    inherit their *owning file's* latest red, which is the second key.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    (tmp_path / "runs").mkdir()
    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

    mine = "scripts/tests/test_quick.py"
    other = "scripts/tests/test_check_sizes.py"
    nodes = (
        f"{mine}::test_failed_first",
        f"{mine}::test_failed_before",
        f"{mine}::test_failed_last",
        f"{mine}::test_never_itself",
        f"{other}::test_other_file",
    )
    conn = lake.connect()
    for run, when in (
        ("r1", "2026-12-13 10:00:00"),
        ("r2", "2026-12-14 09:00:00"),
        ("r3", "2026-12-14 18:00:00"),
    ):
        conn.execute("INSERT INTO runs (run_id, started_at) VALUES (?, ?)", (run, when))
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES (?, ?, false)",
            (run, run + "sha"),
        )
    for node in nodes:
        conn.execute(
            "INSERT INTO test_coverage (run_id, nodeid, source_file, runner) "
            "VALUES ('r1', ?, 'backend/app/x.py', 'pytest')",
            (node,),
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) "
            "VALUES ('r1', ?, ?, 'passed')",
            (node, node.split("::", 1)[0]),
        )
    # The three known reds, one per run, `r1` oldest. The `r1` node already has its row above, so
    # the oldest red is the outcome moving on that row and the two newer ones are new rows -- a
    # `test_results` row is keyed `(run_id, nodeid)`.
    conn.execute(
        "UPDATE test_results SET outcome = 'failed' WHERE run_id = 'r1' AND nodeid = ?",
        (f"{mine}::test_failed_first",),
    )
    for run, node in (
        ("r2", f"{mine}::test_failed_before"),
        ("r3", f"{mine}::test_failed_last"),
    ):
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES (?, ?, ?, 'failed')",
            (run, node, node.split("::", 1)[0]),
        )
    return tmp_path


def ordered_read(monkeypatch: pytest.MonkeyPatch, **kwargs: object) -> qa.Read:
    """`select` over the known-reds lake, with the git side answering the same blob everywhere."""
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["backend/app/x.py"])
    monkeypatch.setattr(qa, "merge_base", lambda *_a, **_kw: "basesha")
    monkeypatch.setattr(qa, "current_blob", lambda *_a, **_kw: "now")
    monkeypatch.setattr(qa, "blobs_at", lambda _root, _sha, paths: dict.fromkeys(paths, "now"))
    return qa.select(REPO, base="basesha", **kwargs)


def test_the_sample_is_ordered_recent_red_then_owning_file_then_alphabetical(
    known_reds: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole ruling in one order: own red (a), owning file's red (b), alphabet (c)."""
    read = ordered_read(monkeypatch)
    mine = "scripts/tests/test_quick.py"
    assert read.nodeids == [
        f"{mine}::test_failed_last",
        f"{mine}::test_failed_before",
        f"{mine}::test_failed_first",
        f"{mine}::test_never_itself",
        "scripts/tests/test_check_sizes.py::test_other_file",
    ], read.lines
    assert read.rule == "recent-red", read.rule
    assert read.total == 5, read.total


def test_the_cap_keeps_the_likely_head_and_not_the_alphabet(
    known_reds: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "Affected" means likeliest to fail: a cap that took the first 2 by name took the wrong 2."""
    read = ordered_read(monkeypatch, cap=2)
    assert read.total == 5, read.lines
    assert [node.split("::")[1] for node in read.nodeids] == [
        "test_failed_last",
        "test_failed_before",
    ]
    assert any("make test-visible" in line for line in read.lines), read.lines


def test_a_lake_with_no_failure_history_says_alphabetical_and_not_recent_red(
    seeded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Never the stronger word for the weaker sort: no red in the lake is a rule, not a silence."""
    read = drive(monkeypatch, now="b", start="b", seen="b")
    assert read.rule == "alphabetical", read.rule
    assert read.total == 1, read.total


def test_a_sample_the_clock_has_room_for_runs_whole_and_reports_the_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other two facets, through the same `stage_affected` the real tree runs.

    The tree this was measured on can only reach `partial 0/40 (time)` (its lake has 5 coverage
    rows, so every sample is whole test files and the head costs 106 s), so the count cut and the
    uncut sample are proved here: same function, a sample the clock has room for.
    """
    nodes = [f"backend/tests/test_n{index:02d}.py" for index in range(40)]
    ran: list[int] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        ran.append(1)
        return 0, "40 passed in 0.4s\n"

    monkeypatch.setattr(quick, "sh", fake_sh)
    for total, expected in ((346, "partial 40/346"), (40, "full 40/40")):
        read = qa.Read(nodeids=nodes, total=total, rule="recent-red")
        read.seconds = dict.fromkeys(nodes, 0.01)
        monkeypatch.setattr(qa, "select", lambda *_a, _read=read, **_kw: _read)
        stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
        assert stage.sample == expected, stage.sample
        assert "ordered: recent-red" in _row(
            quick.render([stage], base="x", seconds=1.0), "affected"
        )
    assert len(ran) == 2, ran
