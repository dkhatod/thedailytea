"""The tool's own proof: `--selftest`, and the `--strict-coverage` rule under test.

`make sabotage` green means "the tool printed BITE", which is exactly as strong as a flake
tool that always returns 0. So each way the engine could be wrong is an entry built to be
wrong, and each answer it must give is graded. The second table grades the coverage rule on
the *exit code*, because that code is what a caller spends: a rule nothing proves is the same
debt one level up, and `--strict-coverage` had neither a caller nor a test until 15 Dec.

Split out of `scripts/sabotage.py` in the same lane that grew it: the file was at its size
budget, and one responsibility per module is cheaper than a raised ceiling.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sabotage import (  # pyrefly: ignore[missing-import]  # a path import
    BASELINE,
    BITE,
    EXIT_OK,
    EXIT_SILENT,
    INEFFECTIVE,
    SILENT,
    TIMEOUT,
    WRONG,
    Entry,
    Row,
    run_catalogue,
)


@dataclass(frozen=True)
class Case:
    name: str
    expected: str
    status: str

    @property
    def ok(self) -> bool:
        return self.status == self.expected


GATE_SCRIPT = """#!/bin/sh
if grep -q 'VALUE = 2' guarded.py; then
  echo "guard: VALUE grew past its budget"
  exit 3
fi
echo "guard: VALUE is 1"
"""

#: The same mutation, a red for a reason that is not the mutant's: a coincidence.
WRONG_GATE_SCRIPT = """#!/bin/sh
if grep -q 'VALUE = 2' guarded.py; then
  echo "something else broke"
  exit 3
fi
echo "guard: VALUE is 1"
"""


def _case_entry(**overrides: object) -> Entry:
    fields: dict[str, object] = {
        "name": "case",
        "guard": "scripts/sabotage.py::selftest",  # a real pointer: the sweep reads scripts/
        "target": "guarded.py",
        "find": "VALUE = 1",
        "replace": "VALUE = 2",
        "gate": "sh gate.sh",
        "expect": "VALUE grew past its budget",
    }
    fields.update(overrides)
    return Entry(**fields)  # type: ignore[arg-type]


#: Each way the tool could be wrong, and the verdict that must come back.
SELFTEST_CASES: tuple[tuple[str, Entry], ...] = (
    ("bite", _case_entry()),
    ("ineffective", _case_entry(find="VALUE = 99", replace="VALUE = 98")),
    ("silent", _case_entry(replace="KEEP = 'silenced'")),
    (
        "wrong-reason",
        _case_entry(gate="sh wrong.sh"),
    ),
    ("baseline-red", _case_entry(gate="sh -c 'echo baseline broken; exit 4'")),
    ("timeout", _case_entry(gate="sleep 5")),
)


def selftest(workdir: Path, verdict: Callable[[Row], str] | None = None) -> list[Case]:
    """Run the tool against entries built to be wrong, and grade its verdicts.

    Without this, `make sabotage` green means "the tool printed BITE", which is
    exactly as strong as a flake tool that always returns 0. `verdict` is the
    seam a caller uses to prove this function itself can fail.
    """
    cases: list[Case] = []
    for name, entry in SELFTEST_CASES:
        root = Path(workdir) / name
        (root / "guarded.py").parent.mkdir(parents=True, exist_ok=True)
        (root / "guarded.py").write_text("VALUE = 1\nKEEP = 'k'\n", encoding="utf-8")
        (root / "gate.sh").write_text(GATE_SCRIPT, encoding="utf-8")
        (root / "wrong.sh").write_text(WRONG_GATE_SCRIPT, encoding="utf-8")
        report = run_catalogue([entry], root, echo=lambda line: None, timeout=0.3)
        row = report.rows[0]
        status = verdict(row) if verdict else row.status
        cases.append(Case(name, _expected(name), status))
    return cases


#: The one discovered guard the coverage cases are built around: `_tests_in` reads a name, it
#: does not run anything, so a `def test_` that asserts nothing is the honest fixture.
#: The discovered guard the coverage cases are built around. Split so the coverage case can name
#: the *same* id discovery reads without writing a `path::symbol` citation: `scripts/` is swept
#: for pointers to code, and a fixture path is not code this tree has.
GUARD = "scripts/test_guard.py"
GUARD_FILE = "def test_guarded() -> None:\n    assert True\n"


@dataclass(frozen=True)
class CoverageCase:
    """One way `--strict-coverage` could be wrong, and the exit code that must come back."""

    name: str
    covered: bool  # a biting mutation covers the single discovered guard
    strict: bool
    stub: bool  # an UNPROVABLE row is in the catalogue
    expected: int


#: The four answers the flag has. `named debt` stays green because a gap the reader can argue
#: with is not a lie; the flag's whole job is to make it a failure when a gate asks for proof.
COVERAGE_CASES: tuple[CoverageCase, ...] = (
    CoverageCase("strict-uncovered", covered=False, strict=True, stub=False, expected=EXIT_SILENT),
    CoverageCase("gap-named", covered=False, strict=False, stub=False, expected=EXIT_OK),
    CoverageCase("strict-unprovable", covered=True, strict=True, stub=True, expected=EXIT_SILENT),
    CoverageCase("stub-named", covered=True, strict=False, stub=True, expected=EXIT_OK),
)


def coverage_selftest(workdir: Path) -> list[Case]:
    """`--strict-coverage` graded on the exit code, because that code is what a gate spends.

    Without this the flag is a claim about itself: it was written, had no caller and no test,
    and a rule nothing proves is the same debt one level up.
    """
    cases: list[Case] = []
    for case in COVERAGE_CASES:
        root = Path(workdir) / case.name
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        (root / GUARD).write_text(GUARD_FILE, encoding="utf-8")
        (root / "guarded.py").write_text("VALUE = 1\nKEEP = 'k'\n", encoding="utf-8")
        (root / "gate.sh").write_text(GATE_SCRIPT, encoding="utf-8")
        entries = [_case_entry(guard=f"{GUARD}::" + "test_guarded")] if case.covered else []
        report = run_catalogue(
            entries,
            root,
            echo=lambda line: None,
            timeout=0.3,
            guard_globs=(GUARD,),
            unprovable={"scripts/sabotage_selftest.py::CoverageCase": "a shape"}
            if case.stub
            else {},
            strict_coverage=case.strict,
        )
        cases.append(Case(case.name, str(case.expected), str(report.exit_code)))
    return cases


def _expected(name: str) -> str:
    return {
        "bite": BITE,
        "ineffective": INEFFECTIVE,
        "silent": SILENT,
        "wrong-reason": WRONG,
        "baseline-red": BASELINE,
        "timeout": TIMEOUT,
    }[name]
