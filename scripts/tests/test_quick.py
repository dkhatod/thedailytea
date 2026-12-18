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

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared lake fixture, not a package

import quick  # noqa: E402  # pyrefly: ignore[missing-import]
import quick_affected as qa  # noqa: E402  # pyrefly: ignore[missing-import]
from core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from quick_lake import drive  # noqa: E402  # pyrefly: ignore[missing-import]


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
    stage = quick.stage_static(
        files=["scripts/quick.py", "scripts/tests/test_who.py"], base="origin/main"
    )
    linted = seen[0][seen[0].index("verify-static") + 1]
    assert "test_who.py" not in linted, linted
    assert "scripts/quick.py" in linted, linted
    assert any("not in the tree" in line for line in stage.skipped), stage.skipped
    assert not stage.reds, stage.reds


def test_the_static_stage_hands_its_base_to_the_contract_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The contract row attributes a break against a base, so the stage hands it its own."""
    seen: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        seen.append(argv)
        return 0, ""

    monkeypatch.setattr(quick, "sh", fake_sh)
    quick.stage_static(files=["scripts/quick.py"], base="abc1234")
    assert "BASE=abc1234" in seen[0], seen[0]


def test_the_static_stage_still_checks_contracts_with_no_python_changed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A pyproject.toml-only diff is 0 python files: the stage skips the linters, not the row."""
    seen: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        seen.append(argv)
        return 0, "import-contracts: skipped, not passed — no contracted module"

    monkeypatch.setattr(quick, "sh", fake_sh)
    stage = quick.stage_static(files=[], base="abc1234")
    assert seen == [["make", "--no-print-directory", "verify-contracts", "BASE=abc1234"]], seen
    assert stage.measured and not stage.reds, (stage.measured, stage.reds)
    assert any("contract row" in line for line in stage.skipped), stage.skipped


def test_a_contract_red_with_no_python_changed_reds_the_static_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The row exits 1: the stage is red, not skipped with its no-python message."""
    monkeypatch.setattr(
        quick,
        "sh",
        lambda *_a, **_kw: (1, "import-contracts: FAIL — this diff breaks 1 contract row"),
    )
    stage = quick.stage_static(files=[], base="HEAD")
    assert stage.measured and stage.reds, (stage.measured, stage.reds)
    assert "import-contracts: FAIL" in stage.reds[0], stage.reds


# ------------------------------------- the exit code may not hide a verdict it already holds (F6)
#
# `make quick` exits 2 on every run of this tree while carrying three real reds, and
# `ops_types.status_of` maps 2 to NOT MEASURED -- so the nightly page lost them and `step.hard`
# could not fire. It is the same shape `ops.py` records as already fixed for `selftest`: three reds
# is a red no matter which code carries it. Owner ruling: **1 whenever any stage is red; 2 only
# when nothing is red and a stage declined to measure.**


def _quiet_stages(monkeypatch: pytest.MonkeyPatch, **overrides: quick.Stage) -> None:
    """Monkeypatch all four stages: the ones named in `overrides`, and empty ones for the rest."""
    for name in ("shape", "static", "sizes", "affected"):
        stage = overrides.get(name, quick.Stage(name, quick.STAGE_BUDGET[name]))
        monkeypatch.setattr(quick, f"stage_{name}", lambda _s=stage, **_kw: _s)


def test_a_red_outranks_a_stage_that_could_not_measure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Three reds that travel as `exit 2` are three reds `ops` reports as NOT MEASURED.

    Measured on this tree: `make quick` → `3 red(s)`, `exit 2`. `status_of` maps 2 to
    NOT MEASURED, so the nightly page said the gate could not look on a tree it had just judged
    red three times, and `step.hard` never fired.
    """
    red = quick.Stage("shape", 20.0, 5.7)
    red.reds.extend(["raw-runner — AssertionError", "docs-gate — a heading"])
    red.measured = True
    lost = quick.Stage("affected", 15.0, 1.5)
    lost.unmeasurable = "affected: the clock, not the cap, is what stopped this sample"
    monkeypatch.setattr(quick, "porcelain", lambda: [])
    _quiet_stages(monkeypatch, shape=red, affected=lost)
    assert quick.main(["--base", "HEAD"]) == 1, "a red must never travel as 2"


def test_the_declined_stage_still_says_so_on_its_own_row(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both facts, not one: the exit is 1 *and* the stage that stopped says NOT MEASURED."""
    red = quick.Stage("sizes", 8.0, 0.2)
    red.reds.append("sizes - size: 1 over budget")
    red.measured = True
    lost = quick.Stage("affected", 15.0, 1.5)
    lost.unmeasurable = "affected: 106 s in the lake vs 12 s left"
    monkeypatch.setattr(quick, "porcelain", lambda: [])
    _quiet_stages(monkeypatch, sizes=red, affected=lost)
    assert quick.main(["--base", "HEAD"]) == 1
    page = capsys.readouterr().out
    assert "quick: exit 1" in page, page
    assert "1 stage(s) NOT MEASURED" in page, "the summary carries the declined stage too"
    affected_row = next(one for one in page.splitlines() if one.startswith("  affected"))
    assert "NOT MEASURED" in affected_row, affected_row


def test_a_decline_with_no_red_anywhere_is_still_exit_2(monkeypatch: pytest.MonkeyPatch) -> None:
    """The other half of the ruling: 2 keeps exactly one meaning, and nothing else may take it."""
    lost = quick.Stage("affected", 15.0, 1.5)
    lost.unmeasurable = "affected: the clock, not the cap, is what stopped this sample"
    monkeypatch.setattr(quick, "porcelain", lambda: [])
    _quiet_stages(monkeypatch, affected=lost)
    assert quick.main(["--base", "HEAD"]) == 2


# ---------------------------------------- a killed child is NOT MEASURED, never a blank red (§59)


def test_a_killed_static_run_is_not_measured_and_never_a_blank_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`proc.TIMEOUT` carries no output, so `static_cause("")` is `""` and the page said `RED: `.

    `harness/core/proc.py:80-81` discards a killed child's every stream; `affected` was fixed for
    exactly this and `static` (a 45 s timeout) was not.
    """
    monkeypatch.setattr(quick, "sh", lambda *_a, **_kw: (proc.TIMEOUT, ""))
    stage = quick.stage_static(files=["scripts/quick.py"], base="HEAD")
    assert not stage.reds, stage.reds
    assert "static" in stage.unmeasurable, stage.unmeasurable
    assert "45 s" in stage.unmeasurable, stage.unmeasurable
    row = next(
        one
        for one in quick.render([stage], base="b", seconds=1.0).splitlines()
        if one.startswith("  static")
    )
    assert "NOT MEASURED" in row, row


def test_a_killed_sizes_run_is_not_measured_and_never_a_blank_red(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`check_sizes` gets 24 s; a kill there printed `RED: sizes - ` with nothing after the dash."""
    monkeypatch.setattr(quick, "sh", lambda *_a, **_kw: (proc.TIMEOUT, ""))
    stage = quick.stage_sizes(base="HEAD")
    assert not stage.reds, stage.reds
    assert "sizes" in stage.unmeasurable, stage.unmeasurable
    assert "24 s" in stage.unmeasurable, stage.unmeasurable


def test_a_clean_tree_sizes_run_arrives_as_vacuous_green_not_a_blank_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Measured on a clean checkout at origin/land/final5: `sizes` was RED asking for a base.

    `check_sizes --changed <base>` on a clean tree now answers `green (vacuous: nothing changed,
    so nothing was checked)`. That is the stage's whole verdict, so the row has to carry it: a
    `green` with nothing under it read the same as a measured zero, which is the one thing the
    vacuous line exists to stop.
    """
    vacuous = "size: green (vacuous: nothing changed, so nothing was checked)\n"
    monkeypatch.setattr(quick, "sh", lambda *_a, **_kw: (0, vacuous))
    stage = quick.stage_sizes(base="HEAD")

    assert not stage.reds and not stage.unmeasurable, (stage.reds, stage.unmeasurable)
    assert any("vacuous" in line for line in stage.detail), stage.detail


def test_a_static_red_with_no_output_at_all_still_names_something(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A non-timeout exit with empty streams is still a red, and it may not be a blank one."""
    monkeypatch.setattr(quick, "sh", lambda *_a, **_kw: (1, ""))
    stage = quick.stage_static(files=["scripts/quick.py"], base="HEAD")
    assert stage.reds, "an exit 1 from the linters is a red"
    assert stage.reds[0].strip() != "static —", stage.reds
    assert "no line on either stream" in stage.reds[0], stage.reds


# ------------------------------------- a stage that stopped measuring says so on its row (F2b)


def test_a_red_row_still_says_the_stage_stopped_measuring() -> None:
    """`stage_shape` sets `unmeasurable` and `continue`s, so a later red left both set and the row
    printed RED with no NOT MEASURED while the process exited 2. The row shows both facts."""
    stage = quick.Stage("shape", 20.0, 20.0)
    stage.reds.append("raw-runner — AssertionError: a raw subprocess.run")
    stage.unmeasurable = "shape: 20.0 s of 20 s spent before instrument-set"
    row = next(
        one
        for one in quick.render([stage], base="b", seconds=1.0).splitlines()
        if one.startswith("  shape")
    )
    assert "RED" in row, row
    assert "NOT MEASURED" in row, row
    assert "spent before instrument-set" in row, row


def test_a_stage_that_measured_some_candidates_never_reads_skipped() -> None:
    """A dirty tree appends a `dirty:` detail to `shape`, and `skipped and not detail` then read
    green -- while a clean tree with one excluded candidate read `skipped`. The state is about the
    work, not about the prose under it."""
    stage = quick.Stage("shape", 20.0, 5.7)
    stage.measured = True
    stage.skipped.append("instrument-set: excluded (0.30 s at 1084f1eaa)")
    stage.detail.append("dirty: 2 path(s) modified (a.py, b.py) — a green here is about the tree")
    row = next(
        one
        for one in quick.render([stage], base="b", seconds=1.0).splitlines()
        if one.startswith("  shape")
    )
    assert "green" in row, row


def test_a_stage_that_ran_nothing_is_skipped_even_with_a_detail() -> None:
    """The other direction of the same rule: no candidate ran, so no verdict was earned."""
    stage = quick.Stage("shape", 20.0, 0.2)
    stage.skipped.append("raw-runner: excluded (9.20 s at 1084f1eaa, over the 5 s budget)")
    stage.detail.append("dirty: 2 path(s) modified (a.py, b.py)")
    row = next(
        one
        for one in quick.render([stage], base="b", seconds=1.0).splitlines()
        if one.startswith("  shape")
    )
    assert "skipped" in row, row
    assert "green" not in row, row


# ------------------------------------- the data page carries what the text page carries (F8)


def test_the_json_page_carries_the_sample_and_the_rule(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`make quick ARGS=--json` had no `sample` and no `rule`, so `red: false` and "ran 0 of 346"
    were unlearnable from the data page -- the text page carried both."""
    stage = quick.Stage("affected", 15.0, 1.5)
    stage.sample = "partial 0/346 (time)"
    stage.rule = "recent-red"
    stage.measured = True
    monkeypatch.setattr(quick, "porcelain", lambda: [])
    _quiet_stages(monkeypatch, affected=stage)
    assert quick.main(["--base", "HEAD", "--json"]) == 0
    out = capsys.readouterr().out
    page = json.loads(out[: out.rindex("}") + 1])
    affected = next(one for one in page["stages"] if one["stage"] == "affected")
    assert affected["sample"] == "partial 0/346 (time)", affected
    assert affected["rule"] == "recent-red", affected
    assert affected["measured"] is True, "why a stage reads `skipped` must be in the data too"


# ------------------------------- the docstring's exit codes enumerate both sources of 2 (§75)


def test_the_docstring_enumerates_both_sources_of_exit_2() -> None:
    """An enumerative list that stops enumerating is a lie: a kill is a second source of 2.

    The assertion is the *sentence that enumerates*, not a word from it: the old one looked for
    `killed`, which occurs twice in this paragraph, so rewriting the list left it green.
    """
    paragraph = quick.__doc__.split("**Exit codes.**", 1)[1].split("**A dirty tree", 1)[0]
    flat = " ".join(paragraph.split())
    enumeration = (
        "there are exactly two such sources: the shape budget ran out before its candidates did, "
        "or a child was killed at its timeout"
    )
    assert enumeration in flat, flat
    assert "whenever any stage is red" in flat, flat


def test_the_footer_is_short_enough_for_a_reader_that_cuts_at_three_hundred() -> None:
    """The footer is page prose and it grew once this week; past 273 characters the ops verdict for
    `make quick` silently reads NOT MEASURED in any reader that cuts `tail(4)` at 300 characters.

    Measured on this box (2026-12-15): the real page reads `red` at 263 and flips at 273
    (`tail(4)` is 300 bytes, the footer 263, the count 8 characters inside the cut). The classifier
    now reads the verdict line, so this is a canary for the fallback path, not the mechanism.
    """
    assert len(quick.FOOTER) < 273, (
        f"FOOTER is {len(quick.FOOTER)} characters: past this length the ops verdict for "
        "`make quick` silently reads NOT MEASURED in a reader that cuts tail(4) at 300"
    )


def test_a_crash_prints_a_broken_line_instead_of_measuring_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A deliberate `RuntimeError`: the process printed a traceback and no verdict, so `ops` read
    `NOT MEASURED` through `make` (exit 2) and `red` directly (exit 1, traceback as the detail).

    A broken instrument is neither. The word is `broken`, and it is printed as a page line because
    `make` erases the exit code: every failed recipe exits 2.
    """

    def boom(*_a: object, **_kw: object) -> None:
        raise RuntimeError("instrument exploded: first line only")

    monkeypatch.setattr(quick, "porcelain", boom)
    code = quick.run_main(["--base", "x"])
    out = capsys.readouterr().out

    assert code == 2, "the code stays 2 (`could not measure`); the word on the page is the contract"
    line = next(one for one in out.splitlines() if one.startswith("quick: exit 2 — broken:"))
    assert "RuntimeError: instrument exploded: first line only" in line, line
    assert "Traceback" not in line, "the verdict is one line; the traceback goes to stderr"


# ------------------------------- the third facet format: named, tested, or deleted (§81) ----


def test_a_killed_affected_run_says_the_count_it_could_not_measure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`partial NOT MEASURED/40 (time)`: a killed child proves nothing, so the numerator is a word.

    The facet was printed but never tested and never named in the docstring. It stays because the
    row would otherwise claim `partial 40/346` -- that it ran all forty it selected -- when the run
    was killed with every stream discarded.
    """
    nodes = [f"backend/tests/test_n{index:02d}.py" for index in range(40)]
    read = qa.Read(nodeids=nodes, total=346, rule="recent-red")
    read.seconds = dict.fromkeys(nodes, 0.01)
    monkeypatch.setattr(qa, "select", lambda *_a, **_kw: read)
    monkeypatch.setattr(quick, "sh", lambda *_a, **_kw: (proc.TIMEOUT, ""))
    stage = quick.stage_affected(base="x", files=["backend/app/x.py"], cap=15.0)
    assert stage.sample == "partial NOT MEASURED/40 (time)", stage.sample
    assert not stage.reds, stage.reds
    assert stage.unmeasurable, stage.unmeasurable
    row = next(
        one
        for one in quick.render([stage], base="x", seconds=1.0).splitlines()
        if one.startswith("  affected")
    )
    assert "NOT MEASURED" in row and "partial NOT MEASURED/40 (time)" in row, row


# ------------------------------------------ one legend, one meaning, in all three places (F7)


def test_the_makefile_legend_does_not_call_exit_2_a_dirty_tree() -> None:
    """`make quick`'s own banner said `2 = dirty tree`; a dirty tree is reported, never fatal.

    One sentence for both legends: `2 = could not be measured (and no stage is red) — see the
    named stage; 1 = red`.
    """
    text = (REPO / "Makefile").read_text()
    recipe = next(
        line for line in text.splitlines() if "scripts/quick.py" in line and "uv run" in line
    )
    assert "dirty tree" not in recipe, recipe
    assert "could not be measured" in recipe, recipe
    assert "1 = red" in recipe, recipe
