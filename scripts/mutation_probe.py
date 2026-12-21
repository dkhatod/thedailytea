"""If this code broke, would our tests notice? Measure detection, not execution.

**The question coverage cannot answer.** Line coverage proves a line ran. It does not prove that a
*wrong* line would be caught. This module breaks one line at a time, runs only the tests that the
lake says executed that line, and reports the share of breaks a named test noticed:

    score = killed / (killed + survived)

**No new dependency.** `cosmic-ray` and `mutmut` were considered and skipped: both pin their own
pytest plugin and rewrite the import path, which changes the thing being measured, and on this tree
they spend minutes on collection per mutant where the run below costs seconds. The mutations come
from Python's own `ast` and `tokenize`, which is why the catalogue is deterministic and why a
mutation is a pair of character offsets: restore is the same bytes, not a checkout.

**Not the regression ledger.** (`scripts/mutation_check.py` was that ledger: a hand-written
manifest of defects that actually shipped, asking "is this known bug still caught?" — priced per
entry. It was deleted by `lane/inventory` on 2026-12-15, because no target, import or test reached
it.) This one generates breaks mechanically over a whole module and answers "how much of this
module's behaviour is *detectable*?" — a rate, priced per mutant. Both were needed; neither answers
the other's question.

**Why the tests are cheap.** `harness/bin/tdt_test_visibility` already stores per-test line ranges
in its lake (`test_coverage.line_ranges`). A mutation at line 120 therefore costs the *one* test
file that executed line 120, not the suite. Without that map the tool would have to run every
importer of the module for every mutant, and the measurement would not fit in a coffee break.
The lake is read, never written: populate it with

    TDT_COVERAGE_NIGHTLY=1 uv run python harness/bin/observe run coverage -- uv run pytest <files>

and the probe picks it up. With no lake rows for the module it falls back to the test files that
*import* the module, says so (`source=importers`), and keeps working — a slow measurement, but a
measurement.

**Verdicts.** *Killed*: a named test failed (`FAILED path::test`). *Survived*: the chosen tests
stayed green. *Invalid*: the mutant broke collection/import, the run hung past `--timeout`, or the
selected tests did not exist — excluded from the score, because a mutant that measures nothing must
not be counted as detection. A mutation on a line no test executed *survives*, and says so: that is
the finding, not an artefact.

**One mutation at a time, in this checkout.** Apply writes the file, runs, then restores the exact
original bytes and proves it with sha256 before the next mutant. The tool refuses to start on a file
that differs from HEAD, so a mutation can never land on somebody's uncommitted work; run it from a
`git coworktree` of your own. A mutant that survives the whole run is a hole in the tests, printed
with file:line and the code, not a number.

**A kill cannot run `finally`.** `scripts/memguard.sh` ends a runaway run with `kill -9`, so the
restore above is not the last word: a marker is written before the first mutation and removed after
the last restore (`mutation_residue.py`), any later run refuses at exit 2 naming the file and the
sha it expects, and `--restore` puts the original bytes back and proves them. One mutated line left
in a checkout is worse than a failed run: the next lane measures a repository that is not the one it
thinks it has.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness" / "bin"

# `scripts/` is not on pyrefly's search path (pyproject owns that list); the sibling import
# resolves at run time because this file always executes from `scripts/`, as the tests do too.
# The repo root is put on the path for the same reason: `harness/core` is a package, not a sibling.
sys.path.insert(0, str(ROOT))

import kill_map  # noqa: E402  # pyrefly: ignore[missing-import]
import mutation_residue  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import ids, proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from mutation_catalogue import (  # noqa: E402  # pyrefly: ignore[missing-import]
    Mutation,
    mutations,
    subsample,
)

# `importer_files`, `lake_files` and `memory_lake` are re-exported here because this module used to
# own them and its tests still reach them through it; the code that runs them lives in
# `mutation_select.py`, where the question "which tests could execute this line" is answered.
from mutation_select import (  # noqa: E402,F401  # pyrefly: ignore[missing-import]
    has_lake_rows,
    importer_files,
    lake_connection,
    lake_files,
    memory_lake,
    select_files,
)

#: The one sentinel for a child we killed at its budget (`harness/core/proc.py`); never a pytest
#: exit code. Named here because the verdicts below are written in terms of it.
TIMEOUT_EXIT = proc.TIMEOUT
#: The bar a module is measured against; a score below it is the finding, not a failure to hide.
TARGET = 0.80


class RestoreError(RuntimeError):
    """The file on disk is not the file we started with.

    The run stops: a mutant left behind is worse than no measurement, and a quiet one is worse
    still.
    """


@dataclass(frozen=True)
class Outcome:
    mutation: Mutation
    verdict: str  # killed | survived | invalid | skipped
    detail: str
    files: tuple[str, ...] = ()
    tests: int = 0
    seconds: float = 0.0
    source: str = ""
    #: Every test the break made fail, in pytest's order. One entry means "only this test
    #: noticed", which is the only reading of *unique* that is not an artefact of `-x`.
    killers: tuple[str, ...] = ()


@dataclass
class Report:
    module: Path
    outcomes: list[Outcome] = field(default_factory=list)
    #: Non-empty when the chosen tests were already red before any mutation. A red baseline makes
    #: every mutant look "killed", so a score taken over one is a fabrication: the tests were not
    #: noticing the break, they were failing for their own reason (found 13 Dec: 40/40 "killed",
    #: every kill attributed to a file that fails at import).
    baseline_failing: str = ""

    def count(self, verdict: str) -> int:
        return sum(1 for one in self.outcomes if one.verdict == verdict)

    @property
    def killed(self) -> int:
        return self.count("killed")

    @property
    def survived(self) -> int:
        return self.count("survived")

    @property
    def invalid(self) -> int:
        return self.count("invalid")

    @property
    def skipped(self) -> int:
        return self.count("skipped")

    @property
    def judged(self) -> int:
        return self.killed + self.survived

    @property
    def score(self) -> float:
        return score(self.killed, self.survived)

    @property
    def survivors(self) -> list[Outcome]:
        return [one for one in self.outcomes if one.verdict == "survived"]

    @property
    def total_seconds(self) -> float:
        return sum(one.seconds for one in self.outcomes)

    def by_kind(self) -> dict[str, tuple[int, int]]:
        """{kind: (killed, survived)} — a weak kind must not hide behind a strong one."""
        counted: dict[str, list[int]] = {}
        for one in self.outcomes:
            if one.verdict not in {"killed", "survived"}:
                continue
            row = counted.setdefault(one.mutation.kind, [0, 0])
            row[0 if one.verdict == "killed" else 1] += 1
        return {kind: (row[0], row[1]) for kind, row in counted.items()}

    def median_seconds(self) -> float:
        return median([one.seconds for one in self.outcomes if one.files])

    def median_tests(self) -> float:
        return median([one.tests for one in self.outcomes if one.files])


def median(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def score(killed: int, survived: int) -> float:
    judged = killed + survived
    return killed / judged if judged else 0.0


# --- apply, judge, restore --------------------------------------------------------------------


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply(path: Path, mutation: Mutation) -> None:
    text = path.read_bytes().decode("utf-8")
    if text[mutation.start : mutation.end] != mutation.old:
        raise RestoreError(f"{path}: the source moved under {mutation.ident}; refuse to guess")
    path.write_bytes((text[: mutation.start] + mutation.new + text[mutation.end :]).encode("utf-8"))


def restore(path: Path, original: str) -> None:
    path.write_bytes(original.encode("utf-8"))


COUNTS = re.compile(r"(\d+) (passed|failed|error|errors)")


def verdict_all(code: int, output: str) -> tuple[str, str, tuple[str, ...]]:
    """(killed|survived|invalid, the first test named or the reason, every test named).

    Exit 1 is the suite noticing something, even when pytest names only a file: a teardown or
    fixture failure prints `ERROR tests/test_x.py - TypeError`, with no nodeid to quote. An
    *interrupted* run (exit 2) or a missing selection measured nothing and is not a kill.

    The tuple is what a kill map needs and what `-x` destroys: with `-x` pytest stops at the first
    failure, so *every* kill looks unique. This function never guesses how many tests would have
    failed; it reports what the output named.
    """
    spotted = ids.spotted_nodeids(output)
    named = [one for one in spotted if ids.parse(one).address]
    killers = tuple(named or spotted)
    if code == 1 and killers:
        return "killed", killers[0], killers
    if code == 0:
        return "survived", "", ()
    if code == TIMEOUT_EXIT:
        return "invalid", "hung past the per-attempt timeout", ()
    if code == 5:
        return "invalid", "no test was collected: the selection is wrong", ()
    if "error during collection" in output or "errors during collection" in output:
        return "invalid", "the mutant stops the module importing", ()
    return "invalid", f"broken run (exit {code}, no failing test named)", ()


def verdict(code: int, output: str) -> tuple[str, str]:
    """(killed|survived|invalid, the first named test or the reason) — `verdict_all`'s first two."""
    found, detail, _killers = verdict_all(code, output)
    return found, detail


def counts(output: str) -> int:
    return sum(int(number) for number, _kind in COUNTS.findall(output))


def run_pytest(
    files: Sequence[str], *, cwd: Path, timeout_s: float, stop_on_first: bool = True
) -> tuple[int, str]:
    """One pytest attempt. A hang is a verdict (invalid), not a crash: the run is killed.

    `stop_on_first` is `-x`, and it is the difference between "a test noticed" and "only this
    test noticed": a kill map must pass False, or it is measuring alphabetical order.
    """
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        *(("-x",) if stop_on_first else ()),
        *files,
    ]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    ran = proc.run(command, cwd=cwd, env=env, timeout=timeout_s)
    if ran.timed_out:
        return TIMEOUT_EXIT, "timeout"
    return ran.code, ran.output


def _prove(path: Path, digest: str) -> None:
    after = sha256(path)
    if after != digest:
        raise RestoreError(
            f"RESTORE FAILED for {path}: {digest[:12]} before, {after[:12]} after. "
            "The run stops rather than leave a mutant in the tree."
        )


def _attempt(
    module: Path,
    one: Mutation,
    files: Sequence[str],
    run: Callable[[Sequence[str]], tuple[int, str]],
    text: str,
    digest: str,
) -> tuple[str, int, str]:
    """One attempt: (failure, exit code, output), with the file restored before returning."""
    try:
        apply(module, one)
        code, output = run(files)
    except Exception as reason:  # a runner that cannot answer is not a kill
        return f"{type(reason).__name__}: {reason}", 0, ""
    finally:
        restore(module, text)
        _prove(module, digest)
    return "", code, output


def probe(
    module: Path,
    chosen: Sequence[Mutation],
    *,
    select: Callable[[Mutation], tuple[tuple[str, ...], str]],
    run: Callable[[Sequence[str]], tuple[int, str]],
    now: Callable[[], float],
    deadline_s: float,
    residue: mutation_residue.Residue | None = None,
) -> Report:
    """Break each mutation in turn, judge it, and put the file back before the next one.

    `residue` is the marker that outlives a SIGKILL: noted just before a mutant is written, cleared
    only once the last restore has been proved.
    """
    original = module.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    report = Report(module)
    started = now()
    try:
        for one in chosen:
            if now() - started > deadline_s:
                report.outcomes.append(
                    Outcome(one, "skipped", f"past the {deadline_s:.0f}s budget for this module")
                )
                continue
            files, source = select(one)
            if not files:
                report.outcomes.append(
                    Outcome(one, "survived", "no covering test", (), 0, 0.0, source)
                )
                continue
            if residue is not None:
                residue.note(one, text)
            began = now()
            failure, code, output = _attempt(module, one, files, run, text, digest)
            if code == TIMEOUT_EXIT and not failure:
                # A busy machine makes a green mutant slow. One slow attempt is retried before the
                # mutant is called a hang, so contention cannot quietly shrink the denominator.
                failure, code, output = _attempt(module, one, files, run, text, digest)
            took = now() - began
            if failure:
                report.outcomes.append(Outcome(one, "invalid", failure, files, 0, took, source))
                continue
            found, detail, killers = verdict_all(code, output)
            report.outcomes.append(
                Outcome(one, found, detail, files, counts(output), took, source, killers)
            )
    finally:
        if sha256(module) != digest:
            restore(module, text)
        _prove(module, digest)
        if residue is not None:
            residue.done()
    return report


# --- which tests: the lake first, the import graph when the lake is silent ---------------------


# --- the command ------------------------------------------------------------------------------


def _describe(one: Outcome) -> str:
    where = f"{one.mutation.line:>4}  {one.mutation.note:<28}"
    if not one.files:
        return f"{one.verdict.upper():<9} {one.mutation.ident:<16} {where} {one.detail}"
    many = "s" if len(one.files) > 1 else ""
    ran = f"{len(one.files)} file{many}, {one.tests} tests, {one.seconds:.1f}s"
    detail = f"  {one.detail}" if one.detail else ""
    return f"{one.verdict.upper():<9} {one.mutation.ident:<16} {where} {ran}{detail}"


def baseline(module: Path, chosen: list[Mutation], select: Any, run: Any) -> str:
    """Run the tests the mutants will use, unmutated. Non-empty means the score cannot be
    trusted."""
    # `select` is `select_files`, which answers (files, where-the-answer-came-from); taking the
    # whole tuple put a str beside tuples in the set and raised TypeError mid-run.
    files = sorted({name for mutation in chosen for name in select(mutation)[0]})
    if not files:
        return ""
    code, output = run(files)
    failing = sorted(set(re.findall(r"(?m)^FAILED (\S+)", output)))
    if code == 0 and not failing:
        return ""
    named = ", ".join(failing[:5]) or f"pytest exit {code} with no FAILED line"
    return f"{len(failing) or 'unknown'} test(s) already failing before mutation: {named}"


def report_module(module: Path, args: argparse.Namespace, root: Path) -> Report:
    catalogue = mutations(module.read_bytes().decode("utf-8"))
    chosen = subsample(catalogue, args.max)
    conn = lake_connection(read_only=True)
    source_file = module.resolve().relative_to(root.resolve()).as_posix()
    source = "lake" if has_lake_rows(conn, source_file) else "importers"
    print(f"# {source_file}: {len(chosen)} of {len(catalogue)} mutants, mapping from {source}")
    if source == "importers":
        print(
            "# no per-test coverage for this module: map it once with\n"
            "#   TDT_COVERAGE_NIGHTLY=1 uv run python harness/bin/observe run coverage -- "
            "uv run pytest <its test files>"
        )
    why = baseline(
        module,
        chosen,
        lambda one: select_files(conn, root, module, one),
        lambda f: run_pytest(f, cwd=root, timeout_s=args.timeout),
    )
    if why:
        return Report(module=module, baseline_failing=why)
    report = probe(
        module,
        chosen,
        select=lambda one: select_files(conn, root, module, one),
        run=lambda files: run_pytest(
            files, cwd=root, timeout_s=args.timeout, stop_on_first=not args.keep_kills
        ),
        now=time.monotonic,
        deadline_s=args.deadline,
        residue=mutation_residue.Residue(root, module, deadline_s=args.deadline),
    )
    for one in report.outcomes:
        print(_describe(one))
        if one.killers and len(one.killers) > 1:
            print(f"          killed by {len(one.killers)} tests: {', '.join(one.killers)}")
    if args.keep_kills:
        kill_map.write(
            report,
            module,
            source=source,
            root=root,
            head=proc.run(["git", "rev-parse", "HEAD"], cwd=root).stdout.strip(),
            file_sha256=sha256(module),
            target=Path(args.keep_kills),
        )
    return report


def _summary(report: Report, module: Path) -> int:
    if report.baseline_failing:
        print(
            f"\n{module}: BASELINE RED -- no score. {report.baseline_failing}\n"
            "        a mutant cannot be 'killed' by a test that was already failing: fix the red\n"
            "        (or narrow the selection) and run again. "
            "Exit 2, because this measured nothing."
        )
        return 2
    judged = report.judged
    print(
        f"\n{module}: score {report.score:.0%} "
        f"(target {TARGET:.0%}) = {report.killed} killed / {judged} judged"
        f"; {report.invalid} invalid, {report.skipped} skipped of {len(report.outcomes)}"
        f"; {report.total_seconds:.0f}s total, median {report.median_seconds():.1f}s"
        f" and {report.median_tests():.0f} tests per mutant"
    )
    kinds = ", ".join(
        f"{kind} {hit}/{hit + miss}" for kind, (hit, miss) in report.by_kind().items()
    )
    print(f"by kind: {kinds}")
    for one in report.survivors:
        print(
            f"\nSURVIVED  {module}:{one.mutation.line}  [{one.mutation.ident}] {one.mutation.note}"
        )
        print(f"    {one.mutation.context}")
        print(f"    ran {len(one.files)} file(s) green: {', '.join(one.files) or 'none'}")
        if one.detail == "no covering test":
            print("    no test executes this line: the break cannot be noticed by construction")
    for one in report.outcomes:
        if one.verdict == "invalid":
            print(f"INVALID   {module}:{one.mutation.line}  [{one.mutation.ident}] {one.detail}")
    # A score exists but nothing was detected: 0% is not a pass, it is "nothing proved" (red team).
    if judged and not report.killed:
        return 2
    return 0 if judged else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="*", help="module (or directory of modules) to mutate")
    parser.add_argument("--max", type=int, default=24, help="mutants per module (default 24)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per attempt")
    parser.add_argument("--deadline", type=float, default=240.0, help="seconds per module")
    parser.add_argument(
        "--restore",
        action="store_true",
        help="put back the bytes an interrupted run left mutated, prove the sha, clear the marker",
    )
    kill_map.add_arguments(parser)
    args = parser.parse_args(argv)

    if args.restore:
        code, message = mutation_residue.restore(ROOT)
        print(message)
        return code
    standing = mutation_residue.refusal(ROOT)
    if standing:
        print(standing, end="")
        return 2

    modules: list[Path] = []
    for name in args.path:
        path = Path(name)
        if path.is_dir():
            modules.extend(sorted(one for one in path.glob("*.py") if one.name != "__init__.py"))
        else:
            modules.append(path)
    if not modules:
        print("nothing to mutate: give a module path or a directory holding modules")
        return 1
    refusal = kill_map.refuse_many(modules, args.keep_kills)
    if refusal:
        print(refusal)
        return 2

    status = 0
    for module in modules:
        tracked = ["git", "status", "--porcelain", "--", str(module)]
        dirty = proc.run(tracked, cwd=ROOT).stdout.strip()
        if dirty:
            print(
                f"refused: {module} has uncommitted edits, so a mutant would land on them.\n"
                "        run this from your own worktree (git coworktree add), on a committed file."
            )
            return 2
        report = report_module(module, args, ROOT)
        status = max(status, _summary(report, module))
        after = proc.run(tracked, cwd=ROOT).stdout.strip()
        print(f"restore: {module} shows no change to git ({sha256(module)[:12]})")
        if after:
            print(f"REFUSED TO FINISH: git still sees {after}")
            return 1
    return status


if __name__ == "__main__":
    sys.exit(main())
