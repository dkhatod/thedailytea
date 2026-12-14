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

**Not `scripts/mutation_check.py`.** That tool replays a hand-written manifest of defects that
actually shipped, and asks "is this known bug still caught?" — a regression ledger, priced per
entry. This one generates breaks mechanically over a whole module and answers "how much of this
module's behaviour is *detectable*?" — a rate, priced per mutant. Both are needed; neither answers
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
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# `scripts/` is not on pyrefly's search path (pyproject owns that list); the import resolves at run
# time because this file always executes from `scripts/`, as the tests do too.
from mutation_catalogue import Mutation, mutations, subsample  # pyrefly: ignore[missing-import]

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "harness" / "bin"
#: Our own sentinel for a killed subprocess, never a pytest exit code.
TIMEOUT_EXIT = 124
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


FAILED_NODEID = re.compile(r"^(?:FAILED|ERROR)\s+(\S+)", re.M)
COUNTS = re.compile(r"(\d+) (passed|failed|error|errors)")


def verdict(code: int, output: str) -> tuple[str, str]:
    """(killed|survived|invalid, the named test or the reason).

    Exit 1 is the suite noticing something, even when pytest names only a file: a teardown or
    fixture failure prints `ERROR tests/test_x.py - TypeError`, with no nodeid to quote. An
    *interrupted* run (exit 2) or a missing selection measured nothing and is not a kill.
    """
    spotted = FAILED_NODEID.findall(output)
    named = [one for one in spotted if "::" in one]
    if code == 1 and (named or spotted):
        return "killed", (named or spotted)[0]
    if code == 0:
        return "survived", ""
    if code == TIMEOUT_EXIT:
        return "invalid", "hung past the per-attempt timeout"
    if code == 5:
        return "invalid", "no test was collected: the selection is wrong"
    if "error during collection" in output or "errors during collection" in output:
        return "invalid", "the mutant stops the module importing"
    return "invalid", f"broken run (exit {code}, no failing test named)"


def counts(output: str) -> int:
    return sum(int(number) for number, _kind in COUNTS.findall(output))


def run_pytest(files: Sequence[str], *, cwd: Path, timeout_s: float) -> tuple[int, str]:
    """One pytest attempt. A hang is a verdict (invalid), not a crash: the run is killed."""
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-x",
        *files,
    ]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell, this module composes every word
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return TIMEOUT_EXIT, "timeout"
    return done.returncode, f"{done.stdout or ''}{done.stderr or ''}"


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
) -> Report:
    """Break each mutation in turn, judge it, and put the file back before the next one."""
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
            found, detail = verdict(code, output)
            report.outcomes.append(Outcome(one, found, detail, files, counts(output), took, source))
    finally:
        if sha256(module) != digest:
            restore(module, text)
        _prove(module, digest)
    return report


# --- which tests: the lake first, the import graph when the lake is silent ---------------------


def _harness() -> tuple[Any, Callable[[list[int]], set[int]]]:
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    from tdt_test_visibility import coverage_collect, lake

    return lake, coverage_collect.expand_lines


def lake_connection(read_only: bool = True) -> object:
    lake, _expand = _harness()
    return lake.connect(read_only=read_only)  # type: ignore[attr-defined]


def memory_lake(rows: Iterable[tuple[str, str, Sequence[int]]]) -> object:
    """An in-memory lake with the real schema: the reader is tested against the writer's DDL."""
    import duckdb

    lake, _expand = _harness()
    conn = duckdb.connect(":memory:")
    lake.ensure_schema(conn)  # type: ignore[attr-defined]
    for nodeid, source_file, ranges in rows:
        conn.execute(
            "INSERT INTO test_coverage (run_id, nodeid, source_file, line_ranges, runner)"
            " VALUES ('r', ?, ?, ?, 'pytest')",
            [nodeid, source_file, list(ranges)],
        )
    return conn


def lake_files(conn: object, source_file: str, line: int) -> tuple[str, ...]:
    """The test *files* whose rows executed `line` of `source_file`."""
    _lake, expand = _harness()
    rows = conn.execute(  # type: ignore[attr-defined]
        "SELECT DISTINCT nodeid, line_ranges FROM test_coverage"
        " WHERE source_file = ? AND (runner IS NULL OR runner = 'pytest')",
        [source_file],
    ).fetchall()
    files = {str(nodeid).split("::")[0] for nodeid, ranges in rows if line in expand(ranges or [])}
    return tuple(sorted(files))


def has_lake_rows(conn: object, source_file: str) -> bool:
    row = conn.execute(  # type: ignore[attr-defined]
        "SELECT 1 FROM test_coverage WHERE source_file = ? LIMIT 1", [source_file]
    ).fetchone()
    return row is not None


def imports_of(path: Path) -> set[str]:
    """Every module name the file imports, including `from pkg import name` as `pkg.name`."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def module_name(path: str) -> str:
    """`backend/app/core/matte.py` -> `app.core.matte` (the name a test imports)."""
    return path.removeprefix("backend/").removesuffix(".py").replace("/", ".")


def importer_files(root: Path, source_file: str, depth: int = 2) -> tuple[str, ...]:
    """Every test file that can execute `source_file`, directly or through `depth - 1` hops.

    One hop is the difference between a measurement and a flattering one: `plan.py` is imported by
    nine test files and reached by nineteen more that import `app.composition.layout`, which imports
    it. A net of only the nine would report holes the other nineteen fill.
    """
    reached = {module_name(source_file), Path(source_file).stem}
    modules = {
        module_name(path.relative_to(root).as_posix()): imports_of(path)
        for path in sorted((root / "backend" / "app").rglob("*.py"))
    }
    for _hop in range(max(depth - 1, 0)):
        reached |= {name for name, edges in modules.items() if edges & reached}
    tests = [
        *sorted((root / "backend" / "tests").rglob("test_*.py")),
        *sorted((root / "scripts" / "tests").rglob("test_*.py")),
    ]
    return tuple(path.relative_to(root).as_posix() for path in tests if imports_of(path) & reached)


def select_files(
    conn: object, root: Path, module: Path, mutation: Mutation
) -> tuple[tuple[str, ...], str]:
    """(test files to run, where that answer came from).

    The lake is per line and stays per line: a mutation on a line no recorded test executed is a
    survivor even though other tests import the module — falling back to the importers there would
    hide the uncovered line behind a green run.
    """
    source_file = module.resolve().relative_to(root.resolve()).as_posix()
    if has_lake_rows(conn, source_file):
        return lake_files(conn, source_file, mutation.line), "lake"
    return importer_files(root, source_file), "importers"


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
    """Run the tests the mutants will use, unmutated. Non-empty means the score cannot be trusted."""
    # `select` is `select_files`, which answers (files, where-the-answer-came-from); taking the
    # whole tuple put a str beside tuples in the set and raised TypeError mid-run (found by the
    # core lane, and by my own smoke test, 13 Dec).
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
        run=lambda files: run_pytest(files, cwd=root, timeout_s=args.timeout),
        now=time.monotonic,
        deadline_s=args.deadline,
    )
    for one in report.outcomes:
        print(_describe(one))
    return report


def _summary(report: Report, module: Path) -> int:
    if report.baseline_failing:
        print(
            f"\n{module}: BASELINE RED -- no score. {report.baseline_failing}\n"
            "        a mutant cannot be 'killed' by a test that was already failing: fix the red\n"
            "        (or narrow the selection) and run again. Exit 2, because this measured nothing."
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
    # A score exists but nothing was detected: 0% is not a pass, it is "nothing proved".
    # The red team found `make mutation-score && echo ok` printing ok beside 0 killed / 3 judged.
    if judged and not report.killed:
        return 2
    return 0 if judged else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", nargs="+", help="module (or directory of modules) to mutate")
    parser.add_argument("--max", type=int, default=24, help="mutants per module (default 24)")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per attempt")
    parser.add_argument("--deadline", type=float, default=240.0, help="seconds per module")
    args = parser.parse_args(argv)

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

    status = 0
    for module in modules:
        dirty = subprocess.run(  # noqa: S603 - fixed git argv, no shell
            ["git", "status", "--porcelain", "--", str(module)],  # noqa: S607 - on PATH by design
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if dirty:
            print(
                f"refused: {module} has uncommitted edits, so a mutant would land on them.\n"
                "        run this from your own worktree (git coworktree add), on a committed file."
            )
            return 2
        report = report_module(module, args, ROOT)
        status = max(status, _summary(report, module))
        after = subprocess.run(  # noqa: S603 - fixed git argv, no shell
            ["git", "status", "--porcelain", "--", str(module)],  # noqa: S607 - on PATH by design
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        print(f"restore: {module} shows no change to git ({sha256(module)[:12]})")
        if after:
            print(f"REFUSED TO FINISH: git still sees {after}")
            return 1
    return status


if __name__ == "__main__":
    sys.exit(main())
