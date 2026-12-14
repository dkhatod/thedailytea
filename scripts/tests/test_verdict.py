"""The verdict's rules, one at a time: what may contribute to SAFE, and what may not.

`scripts/verdict.py` answers one question -- *should I merge this change?* -- and the
only thing worth testing is its honesty. So the decision is a pure function of the facts
its gatherers hand it: every rule below is shown to fail on input before it passes, with
no suite, no lake, no clock and no git. The gatherers get their own tests over recorded
output further down, because a parser that misreads a gate's words is how a red tree
reads as clean (commit 9e4ea688).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verdict  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_answer as answer  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources as sources  # noqa: E402  # pyrefly: ignore[missing-import]
from verdict_answer import (  # noqa: E402  # pyrefly: ignore[missing-import]
    Basis,
    Found,
    Missing,
    Ran,
    Red,
)

STATIC = "uv run python scripts/static_delta.py --base origin/main"
SIZES = "uv run python scripts/check_sizes.py --changed origin/main --base origin/main"
TESTS = 'uv run python harness/bin/observe sql "SELECT ... FROM runs"'
SUITE = 213  # the test files verify_tally says the fast gate runs


def a_basis(**over: object) -> Basis:
    """Every required gate evidenced green and nothing red: the floor a SAFE verdict needs.

    A test that wants another state changes one field, so a failure can only be the rule
    under test: if the floor itself were wrong, every test here would fail together.
    """
    facts: dict[str, object] = {
        "base": "origin/main",
        "base_sha": "db5085eb1234",
        "head_sha": "9152c466abcd",
        "ran": (
            Ran("verify-static", STATIC, 0, "0 introduced, 12 pre-existing"),
            Ran("check-sizes", SIZES, 0, "2 changed file(s) checked, 0 over budget"),
            Ran("verify-fast", TESTS, 0, f"1 run at 9152c466, covered {SUITE}/{SUITE} file(s)"),
        ),
        "missing": (),
        "introduced": (),
        "at_base": (),
        "fixed": (),
        "unattributed": (),
        "outside_scope": (),
        "debt": (),
    }
    facts.update(over)
    return Basis(**facts)  # type: ignore[arg-type]


# --- what may never contribute to SAFE -------------------------------------------------


def test_a_basis_with_every_required_gate_evidenced_is_safe() -> None:
    """The floor itself: green static, green sizes, a full suite run, nothing red."""
    said = answer.decide(a_basis())

    assert said.state == "SAFE", said.reason


def test_a_gate_that_did_not_run_is_unknown_not_safe() -> None:
    """Rule 1: a gate with no evidence cannot contribute to SAFE -- the lake proves it.

    A tree with no run at its sha has measured no test at all. Reporting SAFE there is
    the failure this whole script exists to prevent.
    """
    said = answer.decide(
        a_basis(missing=(Missing("verify-fast", "make verify-fast", "no run at 9152c466"),))
    )

    assert said.state == "UNKNOWN"
    assert "verify-fast" in said.reason
    assert "no run at 9152c466" in said.reason


def test_a_gate_that_ran_vacuous_is_unknown_not_safe() -> None:
    """Rule 2: "green (vacuous: nothing changed)" is a green that measured nothing."""
    said = answer.decide(
        a_basis(
            ran=(
                Ran("verify-static", STATIC, 0, "0 introduced"),
                Ran(
                    "check-sizes",
                    SIZES,
                    0,
                    "green (vacuous: nothing changed, so nothing was checked)",
                    vacuous=True,
                ),
                Ran("verify-fast", TESTS, 0, f"covered {SUITE}/{SUITE}"),
            )
        )
    )

    assert said.state == "UNKNOWN"
    assert "vacuous" in said.reason
    assert "check-sizes" in said.reason


def test_a_partial_run_is_judged_by_the_files_that_reach_the_change() -> None:
    """The merge bar moved: a partial run is measured against *this change*, not the suite.

    Two cases, and both are asserted, because the demoted rule is the one worth keeping: a run
    that covered 12 of 213 files but every file that reaches this change is evidence; the same
    run that covered 5 of the 7 files that reach it is **not** evidence for the other two, and
    the reason names them. The suite-wide fraction alone still buys nothing.
    """
    partial = Ran(
        "verify-fast",
        TESTS,
        0,
        "a --changed selection, not the suite",
        covered=12,
        expected=SUITE,
    )
    with_gaps = answer.decide(
        a_basis(
            ran=(Ran("verify-static", STATIC, 0, "0 introduced"), partial),
            gaps=(answer.Gap("backend/app/services/layouts.py", ("a.py", "b.py"), ()),),
        )
    )

    assert with_gaps.state == "NOT SAFE", with_gaps.reason
    assert "backend/app/services/layouts.py" in with_gaps.reason
    assert "0 of 2" in with_gaps.reason

    complete = answer.decide(
        a_basis(
            ran=(Ran("verify-static", STATIC, 0, "0 introduced"), partial),
            gaps=(),
        )
    )

    assert complete.state == "SAFE", (
        "a partial run that executed every test reaching this change is this change's evidence;"
        f" the suite's own completeness is nightly's question: {complete.reason}"
    )


def test_a_changed_file_outside_every_scope_is_unknown_not_safe() -> None:
    """Rule 5: a file no gate can measure is not a file that passed."""
    said = answer.decide(a_basis(outside_scope=(Found("harness/core/proc.py", SIZES),)))

    assert said.state == "UNKNOWN"
    assert "harness/core/proc.py" in said.reason


def test_an_unattributable_red_is_unknown_not_safe() -> None:
    """A red at this sha with no run at base: nothing says whether it is ours."""
    said = answer.decide(
        a_basis(unattributed=(Red("test_feed::test_compose", "verify-fast", "a red by name"),))
    )

    assert said.state == "UNKNOWN"
    assert "test_feed::test_compose" in said.reason


def test_a_gate_that_exited_non_zero_without_a_named_reason_is_unknown() -> None:
    """An input this verdict could not read is not an input that said "fine"."""
    said = answer.decide(
        a_basis(
            ran=(
                Ran("verify-static", STATIC, 1, "unparseable output", explained=False),
                Ran("check-sizes", SIZES, 0, "1 changed file checked"),
                Ran("verify-fast", TESTS, 0, f"covered {SUITE}/{SUITE}"),
            )
        )
    )

    assert said.state == "UNKNOWN"
    assert "verify-static" in said.reason


# --- what makes it NOT SAFE -----------------------------------------------------------


def test_an_introduced_failure_is_not_safe_and_names_the_file() -> None:
    """Rule 3: a failure this change introduced is the answer, and it carries the file."""
    said = answer.decide(a_basis(introduced=(Red("scripts/probe.py", "ruff F401"),)))

    assert said.state == "NOT SAFE"
    assert said.reason == "ruff F401 in scripts/probe.py"


def test_an_introduced_failure_outranks_missing_evidence() -> None:
    """A red is a red: unknown elsewhere does not soften the one thing already known."""
    said = answer.decide(
        a_basis(
            introduced=(Red("scripts/probe.py", "ruff F401"),),
            missing=(Missing("verify-fast", "make verify-fast", "no run at 9152c466"),),
        )
    )

    assert said.state == "NOT SAFE"


def test_the_reason_names_the_first_introduced_failure_in_a_stable_order() -> None:
    """Two reds, one line: sorted, so two runs over one tree say the same sentence."""
    said = answer.decide(
        a_basis(
            introduced=(
                Red("scripts/zebra.py", "ruff F401"),
                Red("scripts/alpha.py", "ruff E501"),
            )
        )
    )

    assert said.reason == "ruff E501 in scripts/alpha.py"


# --- what is named and does not block -------------------------------------------------


def test_a_red_unchanged_from_base_is_named_and_still_safe() -> None:
    """Rule 4: the inherited red set is named in the basis, never absorbed and never fatal."""
    inherited = Red(
        "test_feed::test_compose",
        "verify-fast",
        "expected 3 entries, got 2",
        fix="make verify-fast",
    )
    basis = a_basis(at_base=(inherited,))

    said = answer.decide(basis)
    drawn = answer.render(said, basis)

    assert said.state == "SAFE"
    assert "test_feed::test_compose" in drawn
    assert "expected 3 entries, got 2" in drawn


def test_a_fixed_red_is_reported_as_good_news_not_as_evidence() -> None:
    """FIXED is named, and on its own it moves nothing: the floor still decides."""
    basis = a_basis(fixed=(Found("test_feed::test_old", TESTS),))

    said = answer.decide(basis)

    assert said.state == "SAFE"
    assert "test_feed::test_old" in answer.render(said, basis)


def test_named_debt_is_reported_without_blocking() -> None:
    """A file over its recorded ceiling at that budget is debt the repo wrote down."""
    basis = a_basis(debt=(Found("scripts/explain_gates.py: 715 lines, over ceiling 700", SIZES),))

    said = answer.decide(basis)
    drawn = answer.render(said, basis)

    assert said.state == "SAFE"
    assert "scripts/explain_gates.py" in drawn


# --- the three states must never be confusable ----------------------------------------


def test_unknown_never_reads_as_safe() -> None:
    """The one property a reader skims for: an unknown first line cannot look like a pass."""
    basis = a_basis(outside_scope=(Found("harness/core/proc.py", SIZES),))

    first = answer.render(answer.decide(basis), basis).splitlines()[0]

    assert first.startswith("VERDICT: UNKNOWN:"), first
    assert "SAFE TO MERGE" not in first


def test_every_state_puts_its_verdict_on_the_first_line() -> None:
    """One block, one answer: the first line is the verdict in all three states."""
    for basis, prefix in (
        (a_basis(), "VERDICT: SAFE TO MERGE"),
        (a_basis(introduced=(Red("scripts/probe.py", "ruff F401"),)), "VERDICT: NOT SAFE: "),
        (
            a_basis(missing=(Missing("verify-fast", "make verify-fast", "no run at 9152c466"),)),
            "VERDICT: UNKNOWN: ",
        ),
    ):
        drawn = answer.render(answer.decide(basis), basis)
        assert drawn.splitlines()[0].startswith(prefix), drawn.splitlines()[0]


def test_the_basis_names_every_gate_that_did_not_run() -> None:
    """Nothing is omitted: every catalogue gate without evidence is printed with its command."""
    basis = a_basis(missing=(Missing("verify-fast", "make verify-fast", "no run at 9152c466"),))
    drawn = answer.render(answer.decide(basis), basis)

    for gate in answer.not_run(basis):
        assert gate.id in drawn, gate.id
        assert gate.reproduce in drawn, gate.id


def test_the_render_states_what_did_not_run_and_what_is_outside_scope() -> None:
    """The sections a reader needs before trusting a green: silent gates, and blind spots."""
    basis = a_basis(outside_scope=(Found("harness/core/proc.py", SIZES),))
    drawn = answer.render(answer.decide(basis), basis)

    assert "NOT RUN" in drawn
    assert "OUTSIDE EVERY SCOPE" in drawn
    assert "harness/core/proc.py" in drawn


def test_json_carries_the_state_and_every_item_with_its_command() -> None:
    """A machine reader gets the same facts, and each item keeps its provenance."""
    basis = a_basis(
        introduced=(Red("scripts/probe.py", "ruff F401", command=STATIC),),
        outside_scope=(Found("harness/core/proc.py", SIZES),),
        missing=(Missing("verify-fast", "make verify-fast", "no run at 9152c466"),),
    )
    payload = json.loads(answer.as_json(answer.decide(basis), basis))

    assert payload["verdict"]["state"] == "NOT SAFE"
    assert payload["basis"]["introduced"][0]["name"] == "scripts/probe.py"
    assert payload["basis"]["introduced"][0]["command"] == STATIC
    assert payload["basis"]["outside_scope"][0]["one"] == "harness/core/proc.py"
    assert payload["basis"]["outside_scope"][0]["command"] == SIZES
    assert payload["basis"]["missing"][0]["command"].startswith("make verify")


# --- the two rules whose order decides which reason a reader sees ---------------------


def test_a_blind_scope_outranks_a_partial_suite_run() -> None:
    """A file no gate can see stays unmeasured however much of the suite a run covered."""
    said = answer.decide(
        a_basis(
            ran=(
                Ran("verify-static", STATIC, 0, "0 introduced"),
                Ran("check-sizes", SIZES, 0, "1 changed file checked"),
                Ran(
                    "verify-fast",
                    TESTS,
                    0,
                    "a selection, not the suite",
                    covered=12,
                    expected=SUITE,
                ),
            ),
            outside_scope=(Found("harness/core/proc.py", SIZES),),
        )
    )

    assert said.state == "UNKNOWN"
    assert "outside every scope" in said.reason


def test_gate_commands_run_in_a_resolved_temp_dir() -> None:
    """A caller-side repair, with its reason kept next to it.

    `static_delta` checks its base ref out under `tempfile.mkdtemp()`, and on this host
    that name is `/var/.../T/x` while ruff reports `/private/var/.../T/x`: every base
    signature is then relativised into `../../../..`, matches nothing, and a tree with no
    change at all reports five introduced failures. Handing the child a resolved TMPDIR
    makes both spellings agree. The defect is `scripts/static_delta.py`'s; this is the one
    line a caller can own instead of editing that file.
    """
    import tempfile

    assert verdict.GATE_ENV["TMPDIR"] == str(Path(tempfile.gettempdir()).resolve())
    assert "private" in verdict.GATE_ENV["TMPDIR"] or not verdict.GATE_ENV["TMPDIR"].startswith(
        "/var"
    )


def test_a_changed_test_file_is_itself_required_coverage() -> None:
    """A test the change edits must be one of the tests the run executed."""
    files = ("backend/tests/test_feed.py",)

    assert verdict.tests_that_reach(("backend/tests/test_feed.py",), files) == (
        "backend/tests/test_feed.py",
    )


def test_a_test_file_outside_verify_tallys_manifest_is_disclosed() -> None:
    """`verify_tally.TREES` omits `scripts/tests`, which `make verify-fast` runs.

    Measured: `tests_that_reach(("scripts/concepts.py",))` returns nothing even though
    `scripts/tests/test_concepts.py` names that module, because the manifest this verdict
    measures coverage against was built from three trees and the gate runs four. The manifest
    belongs to `verify_tally`; the verdict's job is to refuse to treat the gap as measured.
    """
    gap = verdict.manifest_gap(
        ("scripts/concepts.py", "scripts/tests/test_concepts.py"), ("backend/tests/test_feed.py",)
    )

    assert gap == ("scripts/tests/test_concepts.py",)


def test_a_working_tree_that_differs_from_head_is_disclosed() -> None:
    """The lake's runs describe the commit; uncommitted edits are a different tree.

    The verdict cannot know whether the newest run happened before or after the last edit,
    so it says which it is looking at, per sha, and leaves the judgement to the reader who
    knows the order of their own commands.
    """
    note = verdict.tree_drift(("scripts/verdict.py", "scripts/tests/test_verdict.py"))

    assert note is not None
    assert "2 file(s)" in note.one
    assert "HEAD" in note.one
    assert verdict.tree_drift(()) is None


def test_the_sabotage_line_is_the_tools_own_summary_not_a_table_row() -> None:
    """`--slow` quotes sabotage's summary line, which is counts, not a passing table row.

    Measured on this tree: sabotage exits 2 with `15/15 guards bit (15 BITE, 1 UNCOVERED)`,
    because one discovered guard has no mutation. A witness chosen by "the first line with a
    bang in it" printed `BITE verify-static-ruff-check red 0.06s green 0.08s`, which reads
    like a failure and is in fact a guard that bit.
    """
    text = (
        "BITE  arch-importlinter-config  red  2.13s  green  2.33s  files 1  red: ...\n"
        "sabotage: 15/15 guards bit (15 BITE, 1 UNCOVERED); 15 file(s) touched and restored;"
        " tree unchanged (7 -> 7 paths); 36.8s; exit 2\n"
        "UNCOVERED  backend/tests/test_architecture.py::test_x  (a guard with no mutation)\n"
    )

    assert verdict.sabotage_summary(text).startswith("sabotage: 15/15 guards bit")


def test_the_last_sabotage_line_is_used_when_there_is_no_summary() -> None:
    """A tool killed mid-run has no summary: the last word it printed is still the evidence."""
    assert verdict.sabotage_summary("starting\nkilled at the 300 s budget\n") == (
        "killed at the 300 s budget"
    )


# --- the evidence clause: every module this change touches, named, with a remedy ---------
#
# "Is there executed evidence for every module this change touches, and did this change introduce
# a failure?" These are the rules that make the first half of that sentence answerable, and the
# remedy they print is the difference between a gate and a wall.


def test_a_module_whose_owner_tests_did_not_run_is_not_safe_and_names_the_remedy() -> None:
    """Real shape: 8 owner test files reach this change, 2 executed. The other 6 are named."""
    said = answer.decide(
        a_basis(
            gaps=(
                answer.Gap(
                    "backend/app/services/layouts.py",
                    ("backend/tests/test_layouts.py", "backend/tests/test_editions.py"),
                    ("backend/tests/test_layouts.py",),
                ),
            )
        )
    )

    assert said.state == "NOT SAFE", said.reason
    assert "backend/app/services/layouts.py" in said.reason
    assert "1 of 2" in said.reason, "the count of executed owner tests is the evidence"
    shown = answer.render(said, a_basis(gaps=(answer.Gap("m.py", ("a.py",), ()),)))
    assert "NO EVIDENCE FOR" in shown, "the line a lane acts on must be in the output"
    assert "m.py  0 of 1 owner test(s) executed  ->  make test-visible" in shown


def test_a_module_no_test_names_is_a_gap_not_a_pass() -> None:
    """A module with zero owner tests has nothing that *could* execute: the worst shape."""
    said = answer.decide(a_basis(gaps=(answer.Gap("backend/app/fetch/new_source.py", (), ()),)))

    assert said.state == "NOT SAFE", said.reason
    assert "backend/app/fetch/new_source.py" in said.reason
    assert "no test names it" in said.reason


def test_an_escalated_path_is_unknown_and_names_verify_fast() -> None:
    """Escalation is the absence of an answer, not a failure: it says who answers instead."""
    said = answer.decide(
        a_basis(escalated=(answer.Escalated("backend/app/worker.py", "concurrency", "a race"),))
    )

    assert said.state == "UNKNOWN", said.reason
    assert said.reason == "escalated: backend/app/worker.py — run verify-fast"


def test_an_introduced_red_outranks_an_escalation() -> None:
    """A red is an answer; escalation is the absence of one: the answer wins."""
    said = answer.decide(
        a_basis(
            introduced=(Red("backend/tests/test_x.py::test_it", "verify-static"),),
            escalated=(answer.Escalated("backend/app/worker.py", "concurrency", "a race"),),
        )
    )

    assert said.state == "NOT SAFE", said.reason


def test_a_base_run_is_only_needed_to_attribute_a_red() -> None:
    """A tree with no red at HEAD has introduced nothing: demanding a base run would be noise."""
    assert verdict.needs_base(sources.TallyRead()) is False
    red = Red("backend/tests/test_x.py::test_it", "new test red")
    assert verdict.needs_base(sources.TallyRead(unattributed=(red,))) is True


def test_a_usage_error_exits_three_so_it_cannot_be_read_as_unmeasurable() -> None:
    """`make` returns 2 for any failed recipe, so usage needs a code of its own."""
    with pytest.raises(SystemExit) as caught:
        verdict.main(["--no-such-flag"])

    assert caught.value.code == 3


def test_the_escalation_file_declares_five_families_whose_paths_still_exist() -> None:
    """A renamed directory would silently stop escalating: the list is checked against the tree."""
    document = json.loads((SCRIPTS / "escalation_paths.json").read_text(encoding="utf-8"))

    assert "cannot answer" in document["_about"], "the file says what escalation means"
    families = document["families"]
    assert [one["name"] for one in families] == [
        "migrations",
        "auth",
        "concurrency",
        "composition-core",
        "lake",
    ], "five declared families, no sixth invented at review time"
    missing = [
        path
        for one in families
        for path in one["paths"]
        if not (SCRIPTS.parent / path.rstrip("/")).exists()
    ]
    assert not missing, f"escalation paths that no longer exist: {missing}"
    assert all(one["reason"].strip() for one in families), "each family says why, in the file"


def test_the_catalogue_carries_the_verdict_decision_and_all_four_exit_codes() -> None:
    """A gate a lane is told to run must be one `make explain` knows, code by code."""
    entry = next((gate for gate in verdict.explain_gates.GATES if gate.id == "verdict"), None)

    assert entry is not None, "the merge gate has no row in scripts/explain_gates.py"
    assert entry.decision == "merge, or name the evidence that is missing"
    assert {code for code, _why in entry.exits} == {"0", "1", "2", "3"}, (
        "usage must not be readable as unmeasurable"
    )


# --- the join: content, not sha (ADR-0192) ---------------------------------------------
# These run real git against a real repository, because the claim is about blob ids and a
# fake git would only test the fake. The falsifier is the pair: a run ten commits behind must
# still be named for the module that stood still, and must still be refused for the module
# that moved. Both directions use the same repository and the same run.


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed git argv, no shell
        ("git", *args),  # noqa: S607 - git is on PATH
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def a_branch(tmp_path: Path, *, commits: int = 10) -> tuple[Path, str]:
    """A repository where `app.py` stood still for `commits` commits and `notes.md` moved.

    Returns the repo and the sha the run was made at; HEAD is the tip, `commits` later.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    for line in (
        ("init", "-q", "-b", "main"),
        ("config", "user.email", "lane@example.com"),
        ("config", "user.name", "lane"),
    ):
        _git(repo, *line)
    (repo / "app.py").write_text("VALUE = 1\n")
    (repo / "other.py").write_text("OTHER = 1\n")
    (repo / "notes.md").write_text("start\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "the change the run measured")
    measured = _git(repo, "rev-parse", "HEAD")
    for index in range(commits):
        (repo / "notes.md").write_text(f"start\n{index}\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", f"doc {index}")
    return repo, measured


def blobs(repo: Path, sha: str, paths: tuple[str, ...]) -> dict[str, str | None]:
    """`path -> blob id` at one sha, through the same call the gate makes."""
    found = verdict.blob_ids([(sha, path) for path in paths], root=repo)
    return {path: found[(sha, path)] for path in paths}


def test_a_run_ten_commits_back_still_proves_the_module_that_stood_still(tmp_path: Path) -> None:
    """Evidence joins by content: ten commits later `app.py` is the same file, so it counts."""
    repo, measured = a_branch(tmp_path)
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    run = sources.RunRows("r1", measured, False, files=("tests/test_app.py",))

    proved = verdict.measured_paths(
        run, blobs(repo, head, changed), blobs(repo, measured, changed), changed
    )

    owners = {"app.py": ("tests/test_app.py",)}
    assert proved == frozenset({"app.py"}), (
        "the sha moved ten times; the blob did not, and the blob is the identity"
    )
    assert verdict.gaps_for(owners, verdict.evidence_by_module(owners, [run], {"r1": proved})) == ()


def test_one_module_that_moved_after_the_run_is_refused_and_the_other_is_kept(
    tmp_path: Path,
) -> None:
    """One stale blob must not discard the evidence for everything else -- nor count for itself."""
    repo, measured = a_branch(tmp_path)
    (repo / "other.py").write_text("OTHER = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "a later edit to one module")
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py", "other.py")
    run = sources.RunRows("r1", measured, False, files=("tests/test_app.py", "tests/test_other.py"))

    proved = verdict.measured_paths(
        run, blobs(repo, head, changed), blobs(repo, measured, changed), changed
    )
    owners = {"app.py": ("tests/test_app.py",), "other.py": ("tests/test_other.py",)}
    gaps = verdict.gaps_for(owners, verdict.evidence_by_module(owners, [run], {"r1": proved}))

    assert proved == frozenset({"app.py"})
    assert gaps == (answer.Gap("other.py", ("tests/test_other.py",), ()),)


def test_a_dirty_run_proves_the_content_it_recorded(tmp_path: Path) -> None:
    """A run over an uncommitted tree measured *that* content; its blob set is the identity."""
    repo, measured = a_branch(tmp_path)
    (repo / "app.py").write_text("VALUE = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "the edit the run measured but never committed")
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    at_measured = blobs(repo, measured, changed)
    at_head = blobs(repo, head, changed)
    assert at_measured != at_head, "the premise: the commit and the tip disagree about app.py"

    honest = sources.RunRows("r1", measured, True, ("tests/test_app.py",), (), dict(at_head))
    stale = sources.RunRows("r2", measured, True, ("tests/test_app.py",), (), dict(at_measured))

    assert verdict.measured_paths(honest, at_head, at_measured, changed) == frozenset({"app.py"}), (
        "the worktree held exactly the content the tip holds, so the run did measure it"
    )
    assert verdict.measured_paths(stale, at_head, at_measured, changed) == frozenset(), (
        "a recorded overlay that differs from the tip is a different file, however equal the sha"
    )


def test_a_dirty_run_that_recorded_no_content_proves_nothing(tmp_path: Path) -> None:
    """A row from before the blob set existed is `unknown`, never a guess -- both ways."""
    repo, measured = a_branch(tmp_path)
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    at_measured = blobs(repo, measured, changed)
    at_head = blobs(repo, head, changed)
    legacy = sources.RunRows("r1", measured, True, ("tests/test_app.py",), (), None)

    assert verdict.measured_paths(legacy, at_head, at_measured, changed) == frozenset(), (
        "any changed path might be the one it had edited, so it proves none of them"
    )
    clean = sources.RunRows("r2", measured, False, ("tests/test_app.py",), (), None)
    assert verdict.measured_paths(clean, at_head, at_measured, changed) == frozenset({"app.py"}), (
        "a clean row needs no overlay: blobs at its sha are what it measured"
    )


def test_the_newest_matching_run_decides_a_tests_outcome() -> None:
    """Two runs at one sha: the later one's row wins, as the lake's own rule says."""
    row = sources.TestRow
    newest = sources.RunRows("r2", "bbbb", False, (), (row("t::a", "t.py", "passed"),))
    oldest = sources.RunRows("r1", "bbbb", False, (), (row("t::a", "t.py", "failed"),))

    kept = verdict.newest_rows((newest, oldest), ("r1", "r2"))

    assert [one.outcome for one in kept] == ["passed"]
    assert verdict.newest_rows((newest, oldest), ("zzz",)) == (), "a run nobody admits is no row"
