"""A sabotage tool that lies is worse than none, so the tool is tested first.

Four lanes wrote a scripted mutation by hand this week and two found a guard
that could be silenced. Those probes are worth more than the tests they check,
but they prove nothing about *themselves*: a probe that always says "the guard
bit" is a green light nobody can trust (the `/tmp` flake tool that always
returned 0 is the precedent).

Every claim `scripts/sabotage.py` makes about a guard is therefore exercised
here against a scratch tree and a stand-in gate, so the tool's own four ways of
being wrong are each caught by a failing test:

* a mutation that changes nothing reported as a bite (`INEFFECTIVE`);
* a gate that stayed green reported as a bite (`SILENT GUARD`);
* a red for some other reason reported as a bite (`WRONG REASON`);
* a gate that was already red reported as a passage (`BASELINE RED`).

The stand-in gate is a real subprocess with a real exit code: no mocks, so the
red and green runs here are the same code path a real entry takes.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]

ORIGINAL = "VALUE = 1\nKEEP = 'k'\n"

# The stand-in gate: green while VALUE is 1, red with a stated reason when the
# mutation grows it. A shell script, because a gate is a process, not a mock.
GATE = """#!/bin/sh
if grep -q 'VALUE = 2' guarded.py; then
  echo "guard: VALUE grew past its budget"
  exit 3
fi
echo "guard: VALUE is 1"
"""


def sandbox(tmp_path: Path) -> Path:
    """A scratch tree with one guarded file and one stand-in gate."""
    root = tmp_path / "root"
    root.mkdir()
    write(root, "guarded.py", ORIGINAL)
    write(root, "gate.sh", GATE)
    return root


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def entry(**overrides: object) -> sabotage.Entry:
    """A working entry, with one field replaced per test."""
    fields: dict[str, object] = {
        "name": "probe",
        "guard": "guards/test_guard.py::test_probe",
        "target": "guarded.py",
        "find": "VALUE = 1",
        "replace": "VALUE = 2",
        "gate": "sh gate.sh",
        "expect": "VALUE grew past its budget",
    }
    fields.update(overrides)
    return sabotage.Entry(**fields)


def run(tmp_path: Path, *entries: sabotage.Entry, **kwargs: object) -> sabotage.Report:
    root = sandbox(tmp_path)
    return sabotage.run_catalogue(list(entries), root, echo=lambda line: None, **kwargs)


def test_a_guard_that_goes_red_for_the_stated_reason_is_a_bite_and_the_bytes_are_restored(
    tmp_path: Path,
) -> None:
    report = run(tmp_path, entry())

    row = report.rows[0]
    assert row.status == "BITE", row.detail
    assert report.exit_code == 0
    assert (tmp_path / "root" / "guarded.py").read_text() == ORIGINAL
    assert row.files == 1
    assert row.red_s >= 0.0 and row.green_s >= 0.0


def test_a_mutation_that_changes_nothing_is_ineffective_and_exits_2(tmp_path: Path) -> None:
    """The anchor is a promise; a promise the file no longer keeps proves nothing."""
    report = run(tmp_path, entry(find="VALUE = 99", replace="VALUE = 98"))

    assert report.rows[0].status == "INEFFECTIVE"
    assert report.exit_code == 2
    assert (tmp_path / "root" / "guarded.py").read_text() == ORIGINAL


def test_a_gate_that_stays_green_is_a_silent_guard_and_exits_1(tmp_path: Path) -> None:
    """The guard four lanes exist to catch: the mutant lands and nothing notices."""
    report = run(tmp_path, entry(replace="KEEP = 'silenced'"))

    assert report.rows[0].status == "SILENT GUARD"
    assert report.exit_code == 1
    assert (tmp_path / "root" / "guarded.py").read_text() == ORIGINAL


def test_a_red_for_a_different_reason_is_not_a_bite(tmp_path: Path) -> None:
    """A red that does not name the mutant is a coincidence, not evidence."""
    root = sandbox(tmp_path)
    write(root, "gate.sh", GATE.replace("VALUE grew past its budget", "something else broke"))
    report = sabotage.run_catalogue([entry()], root, echo=lambda line: None)

    assert report.rows[0].status == "WRONG REASON"
    assert report.exit_code == 1
    assert (root / "guarded.py").read_text() == ORIGINAL


def test_a_gate_that_is_already_red_is_reported_not_passed(tmp_path: Path) -> None:
    """A baseline that cannot be shown green cannot show that the mutation did it."""
    report = run(tmp_path, entry(gate="sh -c 'echo baseline broken; exit 4'"))

    assert report.rows[0].status == "BASELINE RED"
    assert report.exit_code == 2
    assert (tmp_path / "root" / "guarded.py").read_text() == ORIGINAL


def test_the_file_is_restored_when_the_gate_is_killed_by_the_timeout(tmp_path: Path) -> None:
    """A hung gate must not take the tree with it."""
    report = run(tmp_path, entry(gate="sleep 5"), timeout=0.2)

    assert report.rows[0].status == "TIMEOUT"
    assert report.exit_code == 1
    assert (tmp_path / "root" / "guarded.py").read_text() == ORIGINAL


def test_a_discovered_guard_with_no_mutation_is_named_debt_not_a_failed_measurement(
    tmp_path: Path,
) -> None:
    """Discovery closes the loop, and the exit code says which thing happened.

    A guard with no mutation is *coverage debt*: every catalogued guard bit, so something WAS
    proved, and the gap is printed on every run. Folding it into exit 2 ("nothing proved") pinned
    `make sabotage` at red forever once a permanent UNCOVERED row existed -- a blind reviewer
    caught the command exiting 2 while its own output said 15/15 bit (14 Dec). `--strict-coverage`
    is how a team decides to pay the debt down: then it is exit 1, a named failure.
    """
    root = sandbox(tmp_path)
    write(
        root,
        "guards/test_guard.py",
        "def test_probe():\n    assert True\n\n\ndef test_new_guard():\n    assert True\n",
    )
    debt = sabotage.run_catalogue([entry()], root, echo=lambda line: None)
    # `uncovered()` returns the message the engine prints, not the id: it names the guard AND the
    # pin it exceeds (the pin arrived with the tip audit). Prose here is a debt — reasons are
    # data — and it is named in the lane that owns the engine rather than papered over.
    assert debt.uncovered == [
        "guards/test_guard.py: test_new_guard, and 1 other unproved test(s) no catalogue row "
        "proves, against a pin of 0"
    ], debt.uncovered
    assert debt.exit_code == 0, "the catalogued guard bit; the gap is named, not fatal"

    strict = sabotage.run_catalogue([entry()], root, echo=lambda line: None, strict_coverage=True)
    assert strict.exit_code == 1, "--strict-coverage turns the named gap into a failure"


def test_a_run_that_touches_files_is_named_even_when_every_guard_bit(tmp_path: Path) -> None:
    """The property reviewers doubt: after the run the tree is byte-identical."""
    root = sandbox(tmp_path)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "seed")

    report = sabotage.run_catalogue([entry()], root, echo=lambda line: None)

    assert report.exit_code == 0
    assert report.tree_before == ()
    assert report.tree_after == ()
    assert report.tree_unchanged
    assert git(root, "status", "--porcelain") == ""


def test_a_path_left_behind_by_a_gate_is_a_failed_run(tmp_path: Path) -> None:
    """`git status` empty is asserted, not assumed: a stray path is a red run."""
    root = sandbox(tmp_path)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "seed")
    write(
        root,
        "leaking.sh",
        "#!/bin/sh\ntouch stray.txt\nif grep -q 'VALUE = 2' guarded.py; then\n"
        "  echo 'guard: VALUE grew past its budget'\n  exit 3\nfi\necho 'guard: VALUE is 1'\n",
    )

    report = sabotage.run_catalogue([entry(gate="sh leaking.sh")], root, echo=lambda line: None)

    assert not report.tree_unchanged
    assert report.exit_code == 2
    assert (root / "guarded.py").read_text() == ORIGINAL


def test_the_worst_finding_sets_the_exit_code(tmp_path: Path) -> None:
    """A silent guard outranks an ineffective mutation: somebody should look at it."""
    report = run(
        tmp_path,
        entry(name="silent", replace="KEEP = 'silenced'"),
        entry(name="ineffective", find="NOT IN THE FILE", replace="x"),
    )

    statuses = {row.entry.name: row.status for row in report.rows}
    assert statuses == {"silent": "SILENT GUARD", "ineffective": "INEFFECTIVE"}
    assert report.exit_code == 1


def test_the_selftest_proves_every_way_the_tool_can_be_wrong(tmp_path: Path) -> None:
    """`--selftest` is the tool testing its own verdicts, on a broken entry each."""
    cases = sabotage.selftest(workdir=tmp_path)

    expected = {
        "bite": "BITE",
        "ineffective": "INEFFECTIVE",
        "silent": "SILENT GUARD",
        "wrong-reason": "WRONG REASON",
        "baseline-red": "BASELINE RED",
        "timeout": "TIMEOUT",
    }
    assert {case.name: case.status for case in cases} == expected
    assert all(case.ok for case in cases), [case for case in cases if not case.ok]


def test_the_selftest_fails_when_a_verdict_lies(tmp_path: Path) -> None:
    """The meta-proof: a tool that calls every entry a bite must fail its own selftest."""
    exit_code = sabotage.main(["--selftest", "--workdir", str(tmp_path)], verdict=lambda *_: "BITE")

    assert exit_code == 2


def git(root: Path, *args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ("git", *args),  # noqa: S607 - git is on PATH
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.strip()


__all__ = ["ORIGINAL"]
