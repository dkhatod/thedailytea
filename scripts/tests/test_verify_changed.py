"""`make verify-changed`: the static stage, the selection, the receipt — in that order.

The composition is the target, so the target is what these tests drive: a fake runner records what
was asked for and answers with a chosen exit code, and a fake selection states what the graph
found. Both are the real signatures (`subprocess.run`, `impact.select`), which is why the script
takes them as parameters.

Two properties, and they are the whole point of composing rather than checking into a run:

* **the static stage gates the suite** — a red static stage never starts a 700-second run, and its
  code is the one that comes back;
* **the fallback runs everything and says why** — the four cases `impact.select` cannot attribute
  come back as the whole suite, never as a short green selection.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from scripts import verify_changed
from scripts.impact import Selection

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script


@pytest.fixture(autouse=True)
def _temp_visibility_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Recording is telemetry into the lake: never let a unit test write the shared lake."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)


def _selection(**overrides: object) -> Selection:
    base: dict[str, object] = {
        "base": "origin/main",
        "changed": ("scripts/mod.py",),
        "tests": ("scripts/tests/test_mod.py",),
        "universe": 700,
        "importers": 1,
    }
    base.update(overrides)
    return Selection(**base)  # type: ignore[arg-type]


def _no_fe(_root: Path, _base: str) -> Selection:
    """No frontend change in the python-only cases: the frontend half is DOC_ONLY."""
    return Selection(base="origin/main", changed=(), tests=(), universe=0, importers=0)


class Recorder:
    """The runner: records the argv it was handed and answers with the next code in the list."""

    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.calls: list[tuple[str, str]] = []

    def __call__(
        self, argv: tuple[str, ...], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append((argv[0], " ".join(argv[1:])))
        return subprocess.CompletedProcess(list(argv), self.codes.pop(0), stdout="", stderr="")


def test_a_red_static_stage_never_starts_the_suite(capsys: pytest.CaptureFixture[str]) -> None:
    """The static answer is seconds and the suite is minutes: spend the seconds first, always."""
    run = Recorder(1)
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: _selection()
    )
    assert code == 1
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    assert "static red" in capsys.readouterr().out


def test_the_exit_code_is_the_selected_run_s_own(capsys: pytest.CaptureFixture[str]) -> None:
    """`| tail -5` once made a red suite read green: the child's code comes back unchanged."""
    run = Recorder(0, 2)
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: _selection()
    )
    assert code == 2
    assert run.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "tests FILES=scripts/tests/test_mod.py"),
    ], run.calls
    out = capsys.readouterr().out
    assert "selected 1 of 700 test file(s)" in out, out
    # The number is make's exit code, and the line has to say so: a lane read `red (2)` as two
    # failures and reported that to its manager (14 Dec).
    assert "red, exit 2 (make's code, not a count)" in out, out
    assert "red (2)" not in out, out


def test_a_deletion_only_branch_runs_its_selection(capsys: pytest.CaptureFixture[str]) -> None:
    """A pure deletion has no changed file; that is not a doc-only branch.

    The ACMR diff cannot see a removal, so a deletion-only change arrives with `changed == ()`.
    Treating that as "no python changed" skipped the selection the ladder had just built and
    printed a green with nothing run -- the one shape of this gate that reports a pass it did not
    earn.
    """
    run = Recorder(0, 0)
    removed_only = _selection(
        changed=(), removed=("scripts/gone.py",), rule="deletion (1 importer)"
    )
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: removed_only
    )
    assert code == 0
    assert run.calls[-1] == ("make", "tests FILES=scripts/tests/test_mod.py"), run.calls
    out = capsys.readouterr().out
    assert "no python changed" not in out, out
    assert "selected by deletion" in out, out


def test_the_receipt_line_names_what_the_depth_cap_dropped(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """R3: a bounded selection is printed with its bound, in the line a lane reads.

    The depth cap drops files silently; on a green run that reads as a proof. The dropped count
    and the rule that selected the rest belong in the receipt, beside the seconds and the command.
    """
    run = Recorder(0, 0)
    bounded = _selection(cap_hit=("backend/app/deep/one.py",), rule="imports")
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: bounded
    )
    assert code == 0
    out = capsys.readouterr().out
    assert f"depth ≤ {verify_changed.selector_closure.MAX_TEST_DEPTH}" in out, out
    assert "dropped 1 file(s)" in out, out
    assert "backend/app/deep/one.py" in out, out
    assert "by imports" in out, out


def test_an_unattributable_change_runs_the_whole_suite_and_says_why(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The honesty of the gate: no edge in the graph is not the same as no risk."""
    run = Recorder(0, 0)
    unattributable = _selection(
        tests=(), fallback="no importer: nothing static reaches scripts/mod.py"
    )
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: unattributable
    )
    assert code == 0
    assert run.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "verify-fast"),
    ], run.calls
    out = capsys.readouterr().out
    assert "fell back to the whole suite" in out, out
    assert "no importer" in out, out


def test_an_empty_selection_with_a_change_runs_the_whole_suite(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No fallback reason and no test selected is still not a pass: hand the suite back."""
    run = Recorder(0, 1)
    empty = _selection(tests=())
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: empty
    )
    assert code == 1
    assert run.calls[-1] == ("make", "verify-fast"), run.calls
    assert "empty selection" in capsys.readouterr().out


MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"


def test_the_recipe_hands_the_base_only_when_a_caller_named_one() -> None:
    """The guessed base was in the shell line too, so reverting that line has to be red.

    `make verify-changed` spelled `--base "$(BASE)"`, and `$(BASE)` is a global default of
    `origin/main`: a bare run therefore handed this script a base as if a caller had chosen it,
    which is why `verdict_base.resolve` never got to answer. Measured 15 Dec on this feature line,
    that is 1 082 commits behind HEAD and 735 files of other lanes' work. Parsed rather than run,
    for the reason `test_static_changed` gives: the behaviour is the shell line.
    """
    recipe = (
        MAKEFILE.read_text(encoding="utf-8").split("\nverify-changed:\n", 1)[1].split("\n\n", 1)[0]
    )
    assert "scripts/verify_changed.py" in recipe, recipe
    assert '--base "$(BASE)"' not in recipe, "$(BASE) is origin/main by default: a guessed base"
    assert "CALLER_BASE_ARG" in recipe, "the caller's own BASE, and nothing when they named none"


def test_a_guessed_base_far_behind_head_refuses_before_any_child(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The composed gate must refuse what its static stage refuses, not ask it and report red.

    Measured 15 Dec on this feature line: no claim in the checkout, so `merge-base` named a base
    1 082 commits behind HEAD and 735 files of other lanes' work. The static stage refused that
    (exit 2) and this target called the refusal `static red ...` under a default of `origin/main`,
    which is the same guessed base one layer up. Both now refuse in the resolver's own words, with
    the one thing that narrows it, and neither spends a child on the answer.
    """
    guess = verdict_base.Base("f" * 40, verdict_base.FALLBACK)
    monkeypatch.setattr(verify_changed.verdict_base, "resolve", lambda _explicit: guess)
    monkeypatch.setattr(
        verify_changed.verdict_base, "distance", lambda _ref: verdict_base.STALE_COMMITS + 1
    )
    run = Recorder()

    code = verify_changed.main(
        [], run=run, select_fe=_no_fe, select=lambda _root, _base: _selection()
    )

    assert code == 2, code
    assert run.calls == [], f"a refused base must not spawn a gate: {run.calls}"
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out, out
    assert f"{verdict_base.STALE_COMMITS + 1} commits behind HEAD" in out, out
    assert "BASE = the sha your lane started from" in out, out


def test_the_receipt_names_the_base_and_why_it_was_chosen(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A scoped selection is only as honest as the base it was scoped against, so it is printed.

    `make verdict` already opens with the base and the clause for it; this line is the same fact
    for the gate that selected the files, and it is what lets a lane see that a 735-file run was
    the whole branch rather than its own work.
    """
    claimed = verdict_base.Base(
        "1a2b3c4d", 'recorded when lane "cover" claimed these paths, 42m ago', "claim"
    )
    monkeypatch.setattr(verify_changed.verdict_base, "resolve", lambda _explicit: claimed)
    run = Recorder(0, 0)

    assert (
        verify_changed.main([], run=run, select_fe=_no_fe, select=lambda _root, _base: _selection())
        == 0
    )

    out = capsys.readouterr().out
    assert "1a2b3c4d" in out, out
    assert 'recorded when lane "cover" claimed these paths' in out, out
    assert run.calls[0] == ("make", "verify-static-changed BASE=1a2b3c4d"), run.calls


def test_the_base_is_resolved_by_the_one_module_that_owns_it() -> None:
    """One resolver, not two opinions: read from the source, because a copy would look the same.

    The default this target carried (`origin/main`) was `git merge-base HEAD origin/main` on a
    stacked branch -- the same guessed base `static_changed` had just refused -- so the composed
    gate judged the line's work while its own static stage refused to. A second resolution path
    here would pass every test above and disagree with `make verdict` the day one of them moved.
    """
    text = Path(verify_changed.__file__).read_text(encoding="utf-8")
    assert "verdict_base.resolve(" in text, "the base must come from scripts/verdict_base.py"
    assert 'default="origin/main"' not in text, "a guessed upstream default is a second opinion"
    assert 'default="HEAD"' not in text, "and so is any other ref this file chose itself"
    assert "STALE_COMMITS" not in text, "the refusal is the resolver's clause, not a copy of it"


def test_an_empty_base_is_not_given_and_the_resolver_answers(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`make verify-changed` with no BASE hands this script `""`, which means "derive it".

    The target's recipe spells `--base "$(BASE)"` and nothing else, so an empty argv value is the
    bare target rather than a caller asking for no base. `static_changed` already reads `""` that
    way (its recipe passes the flag only for a command-line BASE, and the flag reads the same
    either way), and the two must answer alike: the resolver decides, and a near base measures.
    """
    monkeypatch.setattr(
        verify_changed.verdict_base, "resolve", lambda _explicit: verdict_base.Base("HEAD", "x")
    )
    run = Recorder(0, 0)

    code = verify_changed.main(
        ["--base", ""], run=run, select_fe=_no_fe, select=lambda _root, _base: _selection()
    )

    assert code == 0, code

    assert run.calls[0] == ("make", "verify-static-changed BASE=HEAD"), run.calls
    assert capsys.readouterr().out


def test_the_gate_is_the_selection_impact_prints() -> None:
    """One selection path: the command `impact-base` prints is the one this target runs.

    Read from the source, not executed: a second selector would pass every test above and still
    disagree with `make impact-base` the day one of them changed.
    """
    text = (Path(verify_changed.__file__)).read_text(encoding="utf-8")
    assert "impact_select" in text, "verify-changed must call impact's select, not its own"
    assert "reverse_closure" not in text, "a second closure here is the second selection path"


def test_a_doc_only_change_runs_no_suite_and_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    """A sentence does not need 7 739 tests, and an empty selection must not read as a pass.

    The static stage carries the two doc sweeps, so for a branch with no python change it is the
    whole answer. The line is printed: "we ran nothing" is only honest when it is visible.
    """
    run = Recorder(0)
    doc_only = _selection(changed=(), tests=())
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: doc_only
    )
    assert code == 0
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    assert "no python changed against the base" in capsys.readouterr().out


def test_a_declared_data_change_runs_its_test_and_is_not_doc_only(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A declared data file's own rung is a selection: no python changed, a test still runs.

    The doc-only branch is `not changed and not removed`; a census-only branch arrives with both
    empty and a test in `tests`. Reading `changed` alone would print "no python changed — the
    suite is not run" and exit 0 over the guard the data move reds -- the exact green-without-
    looking that reviews/p7-night-dispatch.json recorded.
    """
    census = _selection(
        changed=(),
        data=("evidence/projection/census.json",),
        tests=("scripts/tests/test_projection_census.py",),
        rule="data (1 changed data file(s), 1 declared test(s))",
        universe=817,
        importers=0,
    )
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: census
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "no python changed against the base" not in out, out
    assert run.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "tests FILES=scripts/tests/test_projection_census.py"),
    ], run.calls
    assert "selected by data" in out, out


# --- the plan: what the gate says it will run, after it ran it -------------------------------

PLAN_FILE = " — make tests FILES="


def _plan_files(out: str) -> set[str]:
    """The files the plan names, read out of the printed lines the way a pipe would read them.

    Both shapes are parsed, because both are the plan: one line per file, or -- over the block's
    budget -- the one command that names every file.
    """
    named: set[str] = set()
    for line in out.splitlines():
        if PLAN_FILE in line:
            named.add(line.split(PLAN_FILE, 1)[1].strip())
        elif line.startswith("  make tests FILES="):
            named.update(line.split("FILES=", 1)[1].strip().strip('"').split())
    return named


def _ran(out: str) -> set[str]:
    """The files the run actually executed, read off the receipt line it printed."""
    receipt = [line for line in out.splitlines() if " · selection make tests FILES=" in line]
    assert len(receipt) == 1, f"one receipt line names the selection: {out}"
    return set(receipt[0].split("FILES=", 1)[1].strip().strip('"').split())


def test_the_plan_names_exactly_the_files_the_run_ran(capsys: pytest.CaptureFixture[str]) -> None:
    """The claim this lane is: a set equality, printed on both sides.

    A plan that names one test the run skipped is a lie with a friendly face, so this compares
    sets rather than counts and asserts the sides are both visible in the output.
    """
    selected = _selection(
        changed=("scripts/impact.py",),
        tests=("scripts/tests/test_impact.py", "harness/tests/test_scenarios.py"),
        rule="imports",
    )
    run = Recorder(0, 0)
    assert (
        verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: selected
        )
        == 0
    )
    out = capsys.readouterr().out

    planned, ran = _plan_files(out), _ran(out)
    assert planned == ran == set(selected.tests), (planned, ran)
    assert run.calls[-1] == ("make", "tests FILES=" + " ".join(selected.tests)), run.calls
    # After the verdict, not before it: a plan printed first promises files, and the promise is
    # only worth reading once the child's own line is on screen.
    assert out.index("verify-changed: green") < out.index("plan: 2 test file(s)")


def test_plan_only_prints_the_plan_and_spends_no_child(capsys: pytest.CaptureFixture[str]) -> None:
    """`--plan` is for piping: the plan alone, exit 0, and no stage paid for to answer."""
    run = Recorder()
    code = verify_changed.main(
        ["--plan", "--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: _selection()
    )

    assert code == 0, code
    assert run.calls == [], f"a plan is a question about the diff, not a gate: {run.calls}"
    out = capsys.readouterr().out
    assert all(line.startswith(("plan:", "  ")) for line in out.splitlines() if line), out
    assert "verify-changed:" not in out, out
    assert _plan_files(out) == {"scripts/tests/test_mod.py"}, out


def test_plan_with_nothing_attributable_says_so_and_exits_non_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Never an empty success: a pipe must tell "nothing to run" from "nothing wrong"."""
    run = Recorder()
    empty = _selection(changed=("scripts/mod.py",), tests=())
    code = verify_changed.main(
        ["--plan", "--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: empty
    )

    assert code != 0, "an empty plan that exits 0 reads as a pass"
    assert code != 2, "2 is the refused base's code, not the empty plan's"
    assert run.calls == [], run.calls
    out = capsys.readouterr().out
    assert "no test is attributable to these files" in out, out
    assert _plan_files(out) == set(), out

    doc_only = _selection(changed=(), tests=())
    assert (
        verify_changed.main(
            ["--plan", "--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: doc_only
        )
        != 0
    )
    assert "no python changed against the base" in capsys.readouterr().out


def test_a_selection_over_the_block_budget_still_names_every_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ten lines at most, and no file dropped to fit them: the cap is on lines, not on the set."""
    many = _selection(tests=tuple(f"scripts/tests/test_m{i:02d}.py" for i in range(12)))
    run = Recorder(0, 0)
    assert (
        verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: many
        )
        == 0
    )
    out = capsys.readouterr().out

    plan = [line for line in out.splitlines() if line.startswith(("plan:", "  "))]
    assert len(plan) <= 10, plan
    assert _plan_files(out) == set(many.tests), out


def test_an_unclear_subject_names_the_index_verb(capsys: pytest.CaptureFixture[str]) -> None:
    """A change spread over areas has no subject in this view, so the index is named."""
    spread = _selection(changed=("backend/app/x.py", "scripts/y.py"))
    assert (
        verify_changed.main(
            ["--plan", "--base", "HEAD"],
            run=Recorder(),
            select_fe=_no_fe,
            select=lambda _r, _b: spread,
        )
        == 0
    )
    assert "make owns TERM=" in capsys.readouterr().out

    one_area = _selection(changed=("scripts/y.py",))
    verify_changed.main(
        ["--plan", "--base", "HEAD"],
        run=Recorder(),
        select_fe=_no_fe,
        select=lambda _r, _b: one_area,
    )
    assert "make owns TERM=" not in capsys.readouterr().out


def test_plan_mode_keeps_the_refusal_before_any_plan(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Same refusal in both modes: a plan scoped against a guessed base is the trap one layer up."""
    guess = verdict_base.Base("f" * 40, verdict_base.FALLBACK)
    monkeypatch.setattr(verify_changed.verdict_base, "resolve", lambda _explicit: guess)
    monkeypatch.setattr(
        verify_changed.verdict_base, "distance", lambda _ref: verdict_base.STALE_COMMITS + 1
    )
    run = Recorder()

    code = verify_changed.main(
        ["--plan"], run=run, select_fe=_no_fe, select=lambda _r, _b: _selection()
    )

    assert code == 2, code
    assert run.calls == [], run.calls
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out, out
    assert "plan:" not in out, "a refused base has no plan to print"


def test_no_plan_is_printed_where_no_selection_ran(capsys: pytest.CaptureFixture[str]) -> None:
    """The counterexample to the set equality: a plan must not survive a path that ran nothing.

    A static red, a doc-only branch and the whole-suite fallback all run files the plan never
    named, so a plan printed on any of them would be the one lie worth guarding against.
    """
    cases = {
        "static red": (_selection(), (1,)),
        "doc only": (_selection(changed=(), tests=()), (0,)),
        "fallback": (_selection(tests=(), fallback="no importer: x"), (0, 0)),
    }
    for name, (selection, codes) in cases.items():
        run = Recorder(*codes)
        verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b, s=selection: s
        )
        out = capsys.readouterr().out
        assert "plan:" not in out, f"{name} ran files the plan did not name: {out}"

    refused = _selection(tests=(), fallback="declared plugin load site")
    assert (
        verify_changed.main(
            ["--plan", "--base", "HEAD"],
            run=Recorder(),
            select_fe=_no_fe,
            select=lambda _r, _b: refused,
        )
        == 1
    )
    out = capsys.readouterr().out
    assert "no test is attributable to these files" in out, out
    assert "declared plugin load site" in out, "the plan repeats the graph's own refusal"


def test_a_fallback_with_tests_left_intact_names_no_file(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The shape this lane got wrong: `fallback` arrives *with* a test file, and the run ignores it.

    `impact.select` leaves `tests` intact on three rungs that refuse the change -- `blind`
    (`no importer: …`), `loaded` and `removed-and-not-naming` -- because the half it did attribute
    is still worth naming in the reason. The gate reads `fallback` first and hands the whole suite
    back, so a plan that read `tests` alone named a file from a run that executed none of it: edit
    one imported module and one file nothing imports, and `--plan` said `make tests FILES=…` while
    the gate ran `make verify-fast`. Both modes are driven here so they cannot drift apart again.
    """
    reviewed = _selection(
        changed=("scripts/mod.py", "scripts/lonely.py"),
        tests=("scripts/tests/test_mod.py",),
        rule="imports",
        fallback="no importer: nothing static reaches scripts/lonely.py",
    )
    run = Recorder()
    code = verify_changed.main(
        ["--plan", "--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: reviewed
    )

    assert code == 1, f"a plan that names no file that will run is not a success: {code}"
    out = capsys.readouterr().out
    assert "no test is attributable to these files" in out, out
    assert "no importer: nothing static reaches scripts/lonely.py" in out, out
    assert "make verify-fast" in out, "the plan names the command the gate will run instead"
    assert _plan_files(out) == set(), f"the half that was attributed is not the plan: {out}"

    # The same selection through the gate: it runs the suite, and prints no plan at all.
    gate = Recorder(0, 0)
    assert (
        verify_changed.main(
            ["--base", "HEAD"], run=gate, select_fe=_no_fe, select=lambda _r, _b: reviewed
        )
        == 0
    )
    assert gate.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "verify-fast"),
    ], gate.calls
    gate_out = capsys.readouterr().out
    assert "plan:" not in gate_out, f"the run executed no file the plan could name: {gate_out}"


# --- the frontend half: one more Selection, one more target, no second path ------------------


def _fe(**overrides: object) -> Selection:
    base: dict[str, Any] = {
        "base": "origin/main",
        "changed": ("frontend/src/routes/home/+page.svelte",),
        "tests": ("frontend/src/routes/home/covers.e2e.ts",),
        "universe": 30,
        "importers": 0,
        "runner": "frontend",
        "rule": "colocated e2e (1 in 1 route dir(s))",
    }
    base.update(overrides)
    return Selection(**base)


def test_a_frontend_selection_runs_tests_fe_and_prints_its_plan(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A Svelte route change selects nothing in python; the frontend selection is what runs."""
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select=lambda _root, _base: _selection(changed=(), tests=()),
        select_fe=lambda _root, _base: _fe(),
    )
    assert code == 0
    assert run.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "tests-fe FILES=frontend/src/routes/home/covers.e2e.ts"),
    ], run.calls
    out = capsys.readouterr().out
    assert "selected 1 of 30 test file(s)" in out, out
    assert (
        "frontend/src/routes/home/covers.e2e.ts — make tests-fe FILES="
        "frontend/src/routes/home/covers.e2e.ts" in out
    ), out


def test_a_frontend_fallback_runs_the_frontend_floor_not_an_empty_pass(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An unattributable shared component hands back vitest suite + @smoke, not nothing."""
    run = Recorder(0, 0)
    fe = _fe(
        changed=("frontend/src/lib/weather/WeatherPanel.svelte",),
        tests=(),
        fallback="no frontend test reaches frontend/src/lib/weather/WeatherPanel.svelte",
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select=lambda _root, _base: _selection(changed=(), tests=()),
        select_fe=lambda _root, _base: fe,
    )
    assert code == 0
    assert run.calls == [
        ("make", "verify-static-changed BASE=HEAD"),
        ("make", "tests-fe"),
    ], run.calls
    out = capsys.readouterr().out
    assert "no frontend test reaches" in out, out
    assert "make tests-fe" in out, out


def test_plan_prints_the_frontend_selection_beside_the_python_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--plan` must show the frontend tests, and exit 0 when they are what will run."""
    code = verify_changed.main(
        ["--plan", "--base", "HEAD"],
        run=Recorder(),
        select=lambda _root, _base: _selection(changed=(), tests=()),
        select_fe=lambda _root, _base: _fe(),
    )
    assert code == 0, code
    out = capsys.readouterr().out
    assert " — make tests-fe FILES=frontend/src/routes/home/covers.e2e.ts" in out, out


def test_the_owner_tests_cap_carries_a_timeout_budget_into_make_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 1200 s cap arrives in `TDTOBS_OWNER_TESTS_CAP`; `make tests` must get the remainder
    (`cap - static - 30 s`), never the Makefile's 600 s manual default (already pinned above)."""
    monkeypatch.setenv(verify_changed.OWNER_TESTS_CAP_ENV, "1200")
    assert verify_changed._selected_timeout(33.0) == "1137"
    run = Recorder(0, 0)
    assert (
        verify_changed.main(
            ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _r, _b: _selection()
        )
        == 0
    )
    command = run.calls[-1][1]
    assert command.startswith("tests FILES=scripts/tests/test_mod.py TIMEOUT="), command
    assert 1000 <= int(command.rsplit("TIMEOUT=", 1)[1]) <= 1169, command
