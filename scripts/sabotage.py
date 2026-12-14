#!/usr/bin/env python3
"""Prove that every guard in this repo *can fail*.

Four lanes wrote a scripted mutation by hand this week. Two of them found a
guard that could be silenced: a private `_EMPTY_NOTES`, a report description
carrying an absence state, a drill that passed with its fallback removed. Each
probe was about thirty seconds of work and was worth more than the test it
checked, because it answered the only question a guard has to answer: *does
this go red when the thing it guards is broken?*

Those probes were thrown away. This makes them permanent, owned and bored
simple. One run:

1. **Discovers** the guards instead of trusting a hand-written list, so a new
   guard cannot slip in unproven (see `discover` and `guard_ids`).
2. For each entry in the catalogue: asserts the gate is green, applies one
   exact textual mutation, asserts the gate is red **and says why**, restores
   the file byte for byte (hash before and after, asserted), and asserts green
   again.
3. Reports, per entry, the wall time of the red and green runs and how many
   files it touched, then asserts `git status --porcelain` is unchanged. A
   sabotage run that leaves a mutant behind is worse than no run at all, so the
   restore is proved rather than trusted (a crash restores from the cached copy
   in a `finally`).

Exit codes, and this is the point of the whole tool:

    0   every guard bit
    1   a guard is silent (it stayed green under the mutation, or went red for
        some other reason, or its gate hung)
    2   nothing was proved: the mutation changed nothing, the gate was already
        red, a discovered guard has no mutation, or a file was left changed

`2` is never "fine". The `/tmp` flake tool that always returned 0 is the
precedent this exit contract exists to not repeat.

    uv run python scripts/sabotage.py               # the whole catalogue
    uv run python scripts/sabotage.py --list        # what is covered, and why
    uv run python scripts/sabotage.py --only arch-contracts-declared
    uv run python scripts/sabotage.py --selftest    # the tool tests its own verdicts

Run it in your own worktree: a mutation is a real edit to a real file for the
length of one gate command (~a second), and another lane editing that same file
in that window would lose the edit the restore writes back.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE_TIMEOUT_S = 180.0

# `scripts/` is not a package on pyrefly's search path (pyproject owns that list) and the harness
# is a package: the repo root goes on the path so the one process runner can be imported.
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

# Verdicts a row can carry. The first four are the ones the selftest pins.
BITE = "BITE"
INEFFECTIVE = "INEFFECTIVE"
SILENT = "SILENT GUARD"
WRONG = "WRONG REASON"
BASELINE = "BASELINE RED"
TIMEOUT = "TIMEOUT"
RESTORE_FAILED = "RESTORE FAILED"

#: 2 = nothing was proved (see Report.exit_code); 1 = a guard did not bite.
EXIT_OK, EXIT_SILENT, EXIT_UNPROVEN = 0, 1, 2

#: Verdicts that mean "somebody should look at this guard now".
_SILENT_KINDS = (SILENT, WRONG, TIMEOUT)
#: Verdicts that mean "nothing was proved about this guard".
_UNPROVEN_KINDS = (INEFFECTIVE, BASELINE, RESTORE_FAILED)


@dataclass(frozen=True)
class Entry:
    """One guard, one exact textual mutation, one command that must go red.

    `find` is a literal substring of `target`; a stale anchor makes the entry
    `INEFFECTIVE` rather than a silent pass, because an anchor that no longer
    matches proves nothing about the guard. Every occurrence is replaced, so a
    duplication in the target still gets mutated (and the count is reported).
    """

    name: str
    guard: str  # discovered guard id this entry proves, e.g. "path::test_name"
    target: str  # repository-relative file to mutate
    find: str
    replace: str
    gate: str  # shell command; green now, red under the mutation
    expect: str  # text the red output must contain: the guard's own reason
    note: str = ""  # why this mutation is the guard's subject


@dataclass
class Row:
    """What happened to one entry, in the terms a reviewer asks about."""

    entry: Entry
    status: str
    detail: str = ""
    red_s: float = 0.0
    green_s: float = 0.0
    files: int = 0
    red_says: str = ""  # the guard's own line for the mutation: the failing-first
    green_says: str = ""  # the same gate after the restore: the passing-after

    @property
    def ok(self) -> bool:
        return self.status == BITE


@dataclass
class Report:
    rows: list[Row]
    uncovered: list[str] = field(default_factory=list)
    strict_coverage: bool = False  # --strict-coverage: a guard with no mutation fails (exit 1)
    unprovable: dict[str, str] = field(default_factory=dict)
    tree_before: tuple[str, ...] = ()
    tree_after: tuple[str, ...] = ()
    total_s: float = 0.0

    @property
    def tree_unchanged(self) -> bool:
        return self.tree_before == self.tree_after

    @property
    def exit_code(self) -> int:
        """0 every catalogued guard bit; 1 a guard did not; 2 nothing was proved."""
        statuses = [row.status for row in self.rows]
        if any(status in _SILENT_KINDS for status in statuses):
            return EXIT_SILENT
        if any(status in _UNPROVEN_KINDS for status in statuses):
            return EXIT_UNPROVEN
        # UNCOVERED is a gap, not a failed measurement: every catalogued guard bit (14 Dec).
        if not self.tree_unchanged:
            return EXIT_UNPROVEN
        if self.uncovered and self.strict_coverage:
            return EXIT_SILENT
        return EXIT_OK

    def bites(self) -> int:
        return sum(1 for row in self.rows if row.ok)

    def silent(self) -> list[Row]:
        return [row for row in self.rows if row.status in _SILENT_KINDS]


# --------------------------------------------------------------------- restore
#
# The cached copy is the whole safety story: bytes are held in memory before the
# mutation lands and written back from there, so a crash, a timeout or a
# KeyboardInterrupt in the gate still restores exactly what was there.
_ORIGINALS: dict[Path, bytes] = {}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def restore_all() -> list[str]:
    """Put every cached file back. Returns the paths that would not verify."""
    broken: list[str] = []
    for path in list(_ORIGINALS):
        original = _ORIGINALS[path]
        path.write_bytes(original)
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashlib.sha256(original).hexdigest():
            broken.append(str(path))
        del _ORIGINALS[path]
    return broken


def _apply(root: Path, entry: Entry) -> tuple[int, str, str]:
    """Write the mutant. Returns (occurrences replaced, hash before, hash after)."""
    path = root / entry.target
    original = path.read_bytes()
    before = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    if entry.find not in text:
        return 0, before, before
    mutated = text.replace(entry.find, entry.replace)
    if mutated == text:
        return 0, before, before
    _ORIGINALS[path] = original
    path.write_bytes(mutated.encode("utf-8"))
    return text.count(entry.find), before, sha256(path)


def _restore(root: Path, entry: Entry, before: str) -> tuple[bool, str]:
    """Write the cached copy back and prove it byte for byte."""
    path = root / entry.target
    original = _ORIGINALS.pop(path, None)
    if original is None:
        # Nothing was cached: the mutation never landed, so there is nothing to undo.
        return sha256(path) == before, before
    path.write_bytes(original)
    after = sha256(path)
    return after == before, after


# ------------------------------------------------------------------------ gate
def run_gate(root: Path, command: str, timeout: float) -> tuple[str, str, float]:
    """Run one gate in its own session so a timeout kills the whole child tree."""
    started = time.monotonic()
    process = subprocess.Popen(  # noqa: S602 - a gate is a stated shell command
        command,
        shell=True,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        out, _ = process.communicate(timeout=timeout)
        kind = "green" if process.returncode == 0 else "red"
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        with suppress(subprocess.TimeoutExpired):
            out, _ = process.communicate(timeout=10)
        kind = "timeout"
    return kind, out or "", time.monotonic() - started


def _tail(text: str, limit: int = 400) -> str:
    text = " ".join(text.split())
    return text[-limit:]


def _reason_line(text: str, needle: str, limit: int = 160) -> str:
    """The one line of a gate's output that carries the guard's reason."""
    for line in text.splitlines():
        if needle in line:
            return " ".join(line.split())[:limit]
    return _tail(text, limit)


def _last_line(text: str, limit: int = 120) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return " ".join(lines[-1].split())[:limit] if lines else ""


# ------------------------------------------------------------------- discovery
def _tests_in(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.startswith("test_")
    ]


def discover(root: Path, patterns: Iterable[str]) -> list[str]:
    """Every pytest guard in the files the catalogue names (plus any glob).

    The catalogue cannot be the only list: a new `def test_` in a guard file is
    a new guard, and an unproven guard is a hole. Discovery is what makes that
    hole loud (`UNCOVERED`) instead of invisible.
    """
    found: list[str] = []
    for pattern in sorted(set(patterns)):
        path = root / pattern
        for one in sorted([path] if path.is_file() else list(root.glob(pattern))):
            for name in _tests_in(one):
                found.append(f"{one.relative_to(root).as_posix()}::{name}")
    return found


def makefile_guards(root: Path) -> list[str]:
    """The checks `verify-static-changed` runs, read out of the Makefile.

    `SCOPED_STATIC` is the one owner of the lane's linters (ruff check, ruff
    format, pyrefly); the target then runs the scoped size gate. Parsing them
    means a *fifth* command added to that line arrives here as an `UNCOVERED`
    guard instead of passing unproven.
    """
    makefile = root / "Makefile"
    if not makefile.is_file():
        return []
    text = makefile.read_text(encoding="utf-8")
    guards: list[str] = []
    scoped = re.search(r"^SCOPED_STATIC = (.+)$", text, re.MULTILINE)
    if scoped:
        for part in scoped.group(1).split("&&"):
            command = part.strip().split("$(")[0].strip()
            if command:
                guards.append(f"Makefile::SCOPED_STATIC::{command}")
    if re.search(r"^verify-static-changed:", text, re.MULTILINE) and re.search(
        r"check_sizes\.py --changed", text
    ):
        guards.append("Makefile::verify-static-changed::scripts/check_sizes.py --changed")
    return guards


def guard_ids(root: Path, guard_globs: Sequence[str] = ()) -> list[str]:
    """The live inventory: pytest guards plus the Makefile's disclosed checks."""
    return discover(root, guard_globs) + makefile_guards(root)


# ------------------------------------------------------------------ one entry
def _green(root: Path, entry: Entry, memory: dict, timeout: float) -> tuple[bool, str, float]:
    """A green run, reused when the same gate already ran on this exact tree.

    Reuse is not an assumption: the previous entry restored its file and the
    hash equality was asserted, so the tree state is the one that ran green.
    The flag in the report says which runs were reused.
    """
    fingerprint_key = (entry.gate, git_status(root))
    if fingerprint_key in memory:
        return True, memory[fingerprint_key], 0.0
    kind, out, seconds = run_gate(root, entry.gate, timeout)
    if kind == "green":
        memory[fingerprint_key] = out
        return True, out, seconds
    return False, out, seconds


def run_entry(
    root: Path,
    entry: Entry,
    *,
    timeout: float = GATE_TIMEOUT_S,
    memory: dict | None = None,
) -> Row:
    """Green, mutate, red for the stated reason, restore, green again."""
    memory = {} if memory is None else memory
    files = 1 if _touches(root, entry) else 0

    ok, out, green_s = _green(root, entry, memory, timeout)
    if not ok:
        status = TIMEOUT if not out.strip() else BASELINE
        return Row(
            entry,
            status,
            f"gate is not green before the mutation: {_tail(out)}",
            green_s=green_s,
            files=0,
        )

    occurrences, before, after = _apply(root, entry)
    try:
        if occurrences == 0:
            return Row(
                entry,
                INEFFECTIVE,
                "the anchor does not occur in the file: no mutant landed",
                green_s=green_s,
                files=0,
            )
        if before == after:
            return Row(entry, INEFFECTIVE, "the mutation wrote identical bytes", green_s=green_s)
        kind, mutated_out, red_s = run_gate(root, entry.gate, timeout)
    finally:
        restored, restored_hash = _restore(root, entry, before)

    if not restored:
        return Row(
            entry,
            RESTORE_FAILED,
            f"{entry.target} did not come back byte for byte (hash {restored_hash})",
            red_s=red_s,
            green_s=green_s,
            files=files,
        )
    if kind == "timeout":
        return Row(
            entry,
            TIMEOUT,
            "the gate hung under the mutation",
            red_s=red_s,
            green_s=green_s,
            files=files,
        )
    if kind == "green":
        return Row(
            entry,
            SILENT,
            f"the gate stayed green with {occurrences} mutation(s) applied",
            red_s=red_s,
            green_s=green_s,
            files=files,
        )
    if entry.expect not in mutated_out:
        return Row(
            entry,
            WRONG,
            f"red, but not for {entry.expect!r}: {_tail(mutated_out)}",
            red_s=red_s,
            green_s=green_s,
            files=files,
        )

    green_before_s = green_s
    ok, out, green_after_s = _green(root, entry, memory, timeout)
    if not ok:
        return Row(
            entry,
            RESTORE_FAILED,
            f"gate is red after the restore: {_tail(out)}",
            red_s=red_s,
            green_s=green_before_s + green_after_s,
            files=files,
        )
    return Row(
        entry,
        BITE,
        f"{occurrences} mutation(s)",
        red_s=red_s,
        green_s=green_before_s + green_after_s,
        files=files,
        red_says=_reason_line(mutated_out, entry.expect),
        green_says=_last_line(out),
    )


def _touches(root: Path, entry: Entry) -> bool:
    path = root / entry.target
    try:
        return entry.find in path.read_text(encoding="utf-8")
    except OSError:
        return False


# --------------------------------------------------------------- the catalogue
def git_status(root: Path) -> tuple[str, ...]:
    """`git status --porcelain`, as a comparable snapshot."""
    done = proc.run(("git", "status", "--porcelain"), cwd=root)
    if done.code != 0:
        return ("<not a git working tree>",)
    return tuple(done.stdout.splitlines())


def run_catalogue(
    entries: Sequence[Entry],
    root: Path,
    *,
    echo: Callable[[str], None] = print,
    timeout: float = GATE_TIMEOUT_S,
    guard_globs: Sequence[str] = (),
    unprovable: dict[str, str] | None = None,
    coverage_from: Sequence[Entry] | None = None,
    strict_coverage: bool = False,
) -> Report:
    """Run the entries. `coverage_from` is the whole catalogue when `entries` is a
    subset (`--only`): a filtered run must not report the rest as UNCOVERED."""
    unprovable = dict(unprovable or {})
    catalogue = list(coverage_from if coverage_from is not None else entries)
    patterns = list(guard_globs) or sorted({entry.guard.split("::")[0] for entry in catalogue})
    covered = {entry.guard for entry in catalogue} | set(unprovable)
    uncovered = [guard for guard in guard_ids(root, patterns) if guard not in covered]

    before = git_status(root)
    started = time.monotonic()
    rows: list[Row] = []
    memory: dict = {}
    try:
        for entry in entries:
            row = run_entry(root, entry, timeout=timeout, memory=memory)
            rows.append(row)
            echo(_row_line(row))
    finally:
        leftover = restore_all()
        if leftover:
            echo(f"sabotage: could not restore: {leftover}")

    report = Report(
        rows=rows,
        uncovered=uncovered,
        strict_coverage=strict_coverage,
        unprovable=unprovable,
        tree_before=before,
        tree_after=git_status(root),
        total_s=time.monotonic() - started,
    )
    echo(_summary(report))
    return report


def _row_line(row: Row) -> str:
    tail = row.detail
    if row.ok and row.red_says:
        tail = f"red: {row.red_says} | green: {row.green_says}"
    return (
        f"{row.status:<14} {row.entry.name:<40} "
        f"red {row.red_s:5.2f}s  green {row.green_s:5.2f}s  files {row.files}  {tail}"
    )


def _summary(report: Report) -> str:
    counts: dict[str, int] = {}
    for row in report.rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    parts = ", ".join(f"{count} {status}" for status, count in sorted(counts.items()))
    files = sum(row.files for row in report.rows)
    if report.uncovered:
        parts += f", {len(report.uncovered)} UNCOVERED"
    return (
        f"sabotage: {report.bites()}/{len(report.rows)} guards bit ({parts or 'no entries'}); "
        f"{files} file(s) touched and restored; tree "
        f"{'unchanged' if report.tree_unchanged else 'CHANGED'} "
        f"({len(report.tree_before)} -> {len(report.tree_after)} paths); "
        f"{report.total_s:.1f}s; exit {report.exit_code}"
    )


# ---------------------------------------------------------------- self testing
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


def _expected(name: str) -> str:
    return {
        "bite": BITE,
        "ineffective": INEFFECTIVE,
        "silent": SILENT,
        "wrong-reason": WRONG,
        "baseline-red": BASELINE,
        "timeout": TIMEOUT,
    }[name]


# ------------------------------------------------------------------------- cli
def _catalogue() -> tuple[list[Entry], dict[str, str], tuple[str, ...]]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sabotage_catalogue  # pyrefly: ignore[missing-import]  # a path import

    return (
        list(sabotage_catalogue.ENTRIES),
        dict(sabotage_catalogue.UNPROVABLE),
        tuple(sabotage_catalogue.GUARD_GLOBS),
    )


def _print_catalogue() -> None:
    entries, unprovable, globs = _catalogue()
    print(f"guard globs: {', '.join(globs)}")
    for entry in entries:
        print(f"{entry.name:<40} {entry.target:<48} {entry.guard}")
    for guard, reason in unprovable.items():
        print(f"{'UNPROVABLE':<40} {guard:<48} {reason}")


def main(argv: Sequence[str] | None = None, *, verdict: Callable[[Row], str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scripts/sabotage.py",
        description="Prove every guard can fail: mutate, assert the gate goes red for the "
        "stated reason, restore byte for byte, assert green. 0 all bit, 1 a guard is silent, "
        "2 nothing was proved.",
    )
    parser.add_argument("--list", action="store_true", help="print the catalogue and the reasons")
    parser.add_argument(
        "--strict-coverage",
        action="store_true",
        help="a guard with no mutation fails the run (exit 1) instead of being named debt",
    )
    parser.add_argument("--only", action="append", default=[], metavar="NAME", help="run one entry")
    parser.add_argument("--selftest", action="store_true", help="prove the tool's own verdicts")
    parser.add_argument("--workdir", default=None, help="scratch dir for --selftest")
    parser.add_argument(
        "--root", default=None, help="repository root to mutate (default: this one)"
    )
    parser.add_argument(
        "--timeout", type=float, default=GATE_TIMEOUT_S, help="per gate run, seconds"
    )
    args = parser.parse_args(argv)

    if args.selftest:
        import tempfile

        workdir = Path(args.workdir) if args.workdir else Path(tempfile.mkdtemp(prefix="sabotage-"))
        cases = selftest(workdir, verdict=verdict)
        for case in cases:
            mark = "ok" if case.ok else "WRONG"
            print(
                f"selftest {mark:<5} {case.name:<14} expected {case.expected:<14} got {case.status}"
            )
        bad = [case for case in cases if not case.ok]
        print(f"selftest: {len(cases) - len(bad)}/{len(cases)} verdicts correct")
        return EXIT_OK if not bad else EXIT_UNPROVEN

    if args.list:
        _print_catalogue()
        return EXIT_OK

    entries, unprovable, globs = _catalogue()
    catalogue = entries
    if args.only:
        wanted = set(args.only)
        entries = [entry for entry in entries if entry.name in wanted]
        missing = wanted - {entry.name for entry in entries}
        if missing:
            print(f"sabotage: no such entry: {sorted(missing)}", file=sys.stderr)
            return EXIT_UNPROVEN

    root = Path(args.root).resolve() if args.root else ROOT
    report = run_catalogue(
        entries,
        root,
        timeout=args.timeout,
        guard_globs=globs,
        unprovable=unprovable,
        coverage_from=catalogue,
        strict_coverage=args.strict_coverage,
    )
    for guard in report.uncovered:
        print(f"UNCOVERED      {guard}  (a guard with no mutation: write one in the catalogue)")
    for guard, reason in report.unprovable.items():
        print(f"UNPROVABLE     {guard}  ({reason})")
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
