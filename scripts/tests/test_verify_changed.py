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
from pathlib import Path

import pytest
from scripts import verify_changed
from scripts.impact import Selection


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
        ["--base", "HEAD"], run=run, select=lambda _root, _base: _selection()
    )
    assert code == 1
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    assert "static red" in capsys.readouterr().out


def test_the_exit_code_is_the_selected_run_s_own(capsys: pytest.CaptureFixture[str]) -> None:
    """`| tail -5` once made a red suite read green: the child's code comes back unchanged."""
    run = Recorder(0, 2)
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select=lambda _root, _base: _selection()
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
        ["--base", "HEAD"], run=run, select=lambda _root, _base: removed_only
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

    `depth ≤ 4` drops files silently; on a green run that reads as a proof. The dropped count and
    the rule that selected the rest belong in the receipt, beside the seconds and the command.
    """
    run = Recorder(0, 0)
    bounded = _selection(cap_hit=("backend/app/deep/one.py",), rule="imports")
    code = verify_changed.main(["--base", "HEAD"], run=run, select=lambda _root, _base: bounded)
    assert code == 0
    out = capsys.readouterr().out
    assert "depth ≤ 4" in out, out
    assert "dropped 1 file(s)" in out, out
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
        ["--base", "HEAD"], run=run, select=lambda _root, _base: unattributable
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
    code = verify_changed.main(["--base", "HEAD"], run=run, select=lambda _root, _base: empty)
    assert code == 1
    assert run.calls[-1] == ("make", "verify-fast"), run.calls
    assert "empty selection" in capsys.readouterr().out


def test_no_base_is_not_measured() -> None:
    """Nothing to select is a refusal with a reason, never a green run of nothing."""
    run = Recorder()
    assert (
        verify_changed.main(["--base", ""], run=run, select=lambda _root, _base: _selection()) == 2
    )
    assert run.calls == []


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
    code = verify_changed.main(["--base", "HEAD"], run=run, select=lambda _root, _base: doc_only)
    assert code == 0
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    assert "no python changed against the base" in capsys.readouterr().out
