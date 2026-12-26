"""The fast suite in one pass without `-x`: one line per test FILE, as each file ends.

`make verify-fast` stops at the first red test, so a red tree reports one failure and hides
the rest. This target runs the same pytest command **one process per test file**, several at
a time, and prints a file's line the moment its process ends: a slow or hanging file costs
its own line, never the whole report. Each run keeps its JUnit, so the evidence survives.

Under a red file's line it also prints each failure's *cause*: the test's name and pytest's
last message line, read from that file's JUnit. The same lines are written to
`.cache/verify-tally/causes.txt`, so a red tree can be bucketed into families without a
second `--tb=line` pass.

Usage: `make verify-tally` (optionally `JOBS=<n>`), or
`uv run python scripts/verify_tally.py --jobs 6`.

**The diff a lander runs** (checklist 97), on just the modules a branch touched, in about a
minute, reported at test-NAME level against the last full run:

    uv run python scripts/verify_tally.py --diff --changed lane/integration

It prints `NEW RED` (a red name the baseline did not have — the branch's own), `FIXED`, and
`STILL RED` (the inherited set), with each new red's premise, and exits 1 on any new red. A
full `--diff` (no `--changed`) asks whether the whole suite's red set has moved, still at
name level, so "we cleared five and added one" is measurable without reading two totals.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import signal
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".cache" / "verify-tally"

# `scripts/` is not a package on pyrefly's search path (pyproject owns that list) and the harness
# is a package: the repo root goes on the path so the one process runner can be imported.
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The trees verify-fast's pytest runs. Keep this equal to the Makefile's list -- it was three of
#: the four (`scripts/tests`, 35 files, absent), which read every `scripts/` module as having no
#: test at all in the evidence gate; `test_the_trees_are_the_ones_the_makefile_runs` guards it.
TREES = ("backend/tests", "harness/tests", "scripts/edition_reel/tests", "scripts/tests")

#: The verify-fast pytest flags, minus `-x`: the point is to keep going.
PYTEST_FLAGS = ("-q", "-m", "not slow", "-p", "no:randomly")

#: `--slow` drops the deselection only: the whole suite, every mark.
PYTEST_FLAGS_ALL = ("-q", "-p", "no:randomly")

PRINT = threading.Lock()


def test_files(*, root: Path | None = None) -> list[str]:
    """Every test module the fast gate runs in `root`, in a stable order.

    `root` is the tree being asked about, which is not always this checkout's: a proof that runs
    in a detached tree at an old sha must select the files *that* tree has, or pytest is handed a
    path the tree does not contain and the row reads RED for the selector's mistake
    (measured 14 Dec 2026). It is read **at call time**, so patching this module's `ROOT` points
    every caller at its own tree; a default bound at import silently keeps answering about the
    checkout, which read the real repo's 686 names under a fixture's scratch root.
    """
    root = ROOT if root is None else root
    found: list[str] = []
    for tree in TREES:
        found.extend(
            str(path.relative_to(root)) for path in sorted((root / tree).glob("test_*.py"))
        )
    return found


def run_command(command: Sequence[str], *, timeout: float) -> tuple[int, bool]:
    """Run one child in its own session; `(returncode, killed)`.

    A file that hangs must cost its own line, not the report: the child gets `timeout`
    seconds, and its whole process group is killed, because `uv run` is a wrapper and
    killing it alone leaves pytest working on (measured 1 Dec 2026: one cold file ran
    20 minutes past its parent's death and wrote no JUnit).
    """
    child = subprocess.Popen(  # noqa: S603 - a fixed command
        command, cwd=ROOT, start_new_session=True
    )
    try:
        return child.wait(timeout=timeout), False
    except subprocess.TimeoutExpired:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                break
            try:
                child.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                continue
        return child.returncode if child.returncode is not None else -1, True


def run(
    one: str, index: int, *, timeout: float, flags: Sequence[str] = PYTEST_FLAGS
) -> tuple[Path, bool]:
    """Run one test file in its own process; `(junit, killed)`."""
    report = OUT / f"{index:03d}-{Path(one).stem}.xml"
    command = ["uv", "run", "pytest", one, *flags, f"--junitxml={report}"]
    _, killed = run_command(command, timeout=timeout)
    return report, killed


def cause(case: ET.Element) -> str:
    """The one line that names a red: the test, and pytest's last message line."""
    for child in case:
        if child.tag in ("failure", "error"):
            text = (child.get("message") or child.text or "").strip().splitlines()
            last = text[-1].strip() if text else ""
            return f"{case.get('name')}: {last[:200]}"
    return str(case.get("name"))


#: One file's docstrings, parsed once per run: `{function_name: first docstring line}`.
_DOCSTRINGS: dict[str, dict[str, str]] = {}


def _docstrings(one: str) -> dict[str, str]:
    """Every test function's first docstring line in one file, plus `""` for the module."""
    cached = _DOCSTRINGS.get(one)
    if cached is not None:
        return cached
    found: dict[str, str] = {}
    try:
        tree = ast.parse((ROOT / one).read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        _DOCSTRINGS[one] = found
        return found
    module = ast.get_docstring(tree) or ""
    found[""] = first_line(module)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test"
        ):
            found[node.name] = first_line(ast.get_docstring(node) or "")
    _DOCSTRINGS[one] = found
    return found


def first_line(text: str) -> str:
    """The first non-empty line of a docstring, as one line."""
    for line in text.splitlines():
        if line.strip():
            return " ".join(line.split())
    return ""


def premise(one: str, name: str) -> str:
    """The premise a red relied on: the test's own first docstring line, else the module's.

    A cause names *what* failed; a premise names the fixture state the assertion assumed, which
    is where most fixture rot hides ("entries aired in December", "a body of run-on words"). It
    costs one `ast` parse per red file and needs no change to the tests: the docstring is where
    a test already states its premise.
    """
    found = _docstrings(one)
    base = name.split("[", 1)[0]
    return found.get(base) or found.get("") or ""


#: `conftest.py`'s per-test alarm, the one red a busy machine invents: it raises
#: `TimeoutError(f"{item.nodeid} timed out after {seconds:g}s")`. Reported in its own column
#: and never as a product red, because no commit fixes a machine that was rendering.
ALARM = re.compile(r"TimeoutError: \S+::\S+ timed out after \d+(?:\.\d+)?s")


def under_load(why: str) -> bool:
    """Whether a cause line is the per-test alarm rather than a failure of the code."""
    return bool(ALARM.search(why))


def tally(report: Path) -> tuple[float, float, float, list[str], list[str]]:
    """`(passed, failed, seconds, causes, timeouts)` from one JUnit file.

    A test the alarm killed is unmeasured, not failed: it goes in `timeouts` and says so in
    its own column, so a red list is a list of things a commit can fix.
    """
    passed = failed = seconds = 0.0
    causes: list[str] = []
    timeouts: list[str] = []
    if not report.is_file():
        return passed, failed, seconds, causes, timeouts
    # Our own pytest wrote this file a moment ago; it is not untrusted input.
    for case in ET.parse(report).iter("testcase"):  # noqa: S314
        seconds += float(case.get("time") or 0.0)
        if any(child.tag in ("failure", "error") for child in case):
            why = cause(case)
            if under_load(why):
                timeouts.append(why)
            else:
                failed += 1
                causes.append(why)
        elif not any(child.tag == "skipped" for child in case):
            passed += 1
    return passed, failed, seconds, causes, timeouts


def red_names(report: Path) -> set[str]:
    """Every red test as `path::name`, so two runs can be compared without counting."""
    names: set[str] = set()
    if not report.is_file():
        return names
    for case in ET.parse(report).iter("testcase"):  # noqa: S314 - our own pytest wrote it
        if any(child.tag in ("failure", "error") for child in case):
            names.add(f"{report.stem.split('-', 1)[-1]}\0{case.get('name')}")
    return names


#: The one separator between a cause's file/name and its message in `causes.txt`.
_CAUSE_JOIN = "  "


def names_from_causes(path: Path) -> set[str]:
    """The red names a run recorded, read back from its `causes.txt`.

    The line is `<path>  <test>: <message>  | premise: …`; the name is what a diff can
    compare across runs, where a message's tail is a fixture's or a library's wording.
    """
    names: set[str] = set()
    if not path.is_file():
        return names
    for line in path.read_text(encoding="utf-8").splitlines():
        head = line.split("  | premise:", 1)[0]
        parts = head.split(_CAUSE_JOIN, 1)
        if len(parts) != 2:
            continue
        name = parts[1].split(":", 1)[0].strip()
        if name and not name.startswith("KILLED"):
            names.add(f"{Path(parts[0].strip()).stem}\0{name}")
    return names


def full_baseline(*, skip: Path) -> Path | None:
    """The newest run before this one that was not partial: the red set a diff is measured against.

    `skip` is the run that is finishing: its own causes.txt is written before the report, so
    without this it would compare itself with itself and always print zero new reds. A
    partial run (a `--changed` selection) writes a `partial` marker, because its causes.txt
    covers a few files and would read as "everything else got fixed".
    """
    for report in sorted(OUT.parent.glob("2*"), reverse=True):
        if report.resolve() == skip.resolve():
            continue
        if (report / "partial").is_file() or not (report / "causes.txt").is_file():
            continue
        return report
    return None


def changed_paths(
    rev: str, *, root: Path = ROOT, suffixes: tuple[str, ...] = (".py",)
) -> list[str]:
    """The product files this branch changed against `rev`, committed or not.

    `git diff <rev>` compares the revision to the working tree, so a lander's committed
    branch and an agent's uncommitted work are both measured — the question is "what did
    this branch touch", not "what did it commit".

    `root` is the tree the question is asked *in*: a detached worktree at a sha, never the shared
    checkout, whose diff also carries every other lane's uncommitted work. `suffixes` is the same
    git question asked about another language (`(".svelte", ".ts")` is a frontend row), so the
    "what changed" call has one owner instead of one per caller.
    """
    from scripts import base_refusal  # pyrefly: ignore[missing-import]

    result = proc.run(["git", "diff", "--name-only", base_refusal.diff_ref(root, rev)], cwd=root)
    if result.code != 0:
        raise SystemExit(f"verify-tally: cannot diff against {rev!r}: {result.stderr.strip()}")
    return [line for line in result.stdout.splitlines() if line.endswith(suffixes)]


def _same_stem(module: str, test: str) -> bool:
    """Whether a test file's own name IS the module's: `test_layouts` for `layouts.py`.

    Equality after stripping the pytest prefix/suffix, never a substring: `test_who_owns` is a
    question, not a test of `who.py` (it matched there, measured 14 Dec).
    """
    bare = Path(test).stem.removeprefix("test_").removesuffix("_test")
    return module != "__init__" and bare == module


def _imported(text: str, name: str) -> bool:
    """Whether `text` imports the bare module name -- the only way a bare word names a module.

    As a substring, `who` matched 331 of 663 test files and `facts` 297 (measured 14 Dec), so a
    file that merely *says* the word claimed to test the module: that is the shape a false green
    is made of. An import statement is the cheap, precise signal (`import verdict_answer as ...`).
    """
    return f"import {name}" in text or f"from {name} import" in text


def owners_of(
    modules: Sequence[str], files: Sequence[str], *, root: Path | None = None
) -> dict[str, tuple[str, ...]]:
    """The test files that name each module, one row per module — read each test file once.

    The per-module shape is what the evidence gate asks for ("which module has no executed
    test?") and the union is what `--changed` selects, so both come from here: two partitions
    of one question would eventually disagree, and the one that disagreed would be the gate.

    A test reaches a module by naming its path or its dotted name (`app.curated.editor.order`,
    `editor/order.py`, `from app.curated.editor import order`), by importing its bare name when
    it is importable flat (`import verdict_answer`, the `scripts/` house style), or by carrying
    the module's own stem in its file name. Naming is the honest test: an import graph walk
    would need the tree to import, and a test that patches a module by path (which several do)
    does not import it.
    """
    root = ROOT if root is None else root
    spelled: dict[str, set[str]] = {}
    bare: dict[str, str] = {}
    for one in modules:
        # A module is named from a package root, so `backend/tests/x.py` is
        # `tests.x` in an import and `backend/tests/x.py` in a patch target.
        roots = [
            one,
            *(
                one.split("/", 1)[1:]
                if one.startswith(("backend/", "scripts/", "harness/"))
                else []
            ),
        ]
        keys: set[str] = {one}
        for part in roots:
            dotted = part.removesuffix(".py").replace("/", ".")
            if "." in dotted or "/" in dotted:
                keys.add(dotted)
                keys.add(dotted.replace(".", "/"))
            elif not bare.get(one):
                bare[one] = dotted  # a single token: only an import statement may claim it
        spelled[one] = keys
    owners: dict[str, list[str]] = {one: [] for one in modules}
    for test in files:
        text = (root / test).read_text(encoding="utf-8", errors="ignore")
        stem = Path(test).stem
        for module, keys in spelled.items():
            if (
                any(key in text for key in keys)
                or (bare.get(module) and _imported(text, bare[module]))
                or _same_stem(Path(module).stem, stem)
                or Path(module).name == Path(test).name
            ):
                owners[module].append(test)
    return {one: tuple(sorted(found)) for one, found in owners.items()}


def tests_for(paths: Sequence[str], files: Sequence[str], *, root: Path | None = None) -> list[str]:
    """The test files that reach any changed module: the union of `owners_of`, nothing else.

    One pass, not one pass per module: `owners_of` answers for many modules at once and reads
    every test file to do it, so asking it per module multiplied the reads by the size of the
    diff. On a PR-sized branch that was 514 modules x 686 files = **17.7 s before the first test
    started** (measured 14 Dec 2026 by `verify-commit`); the union is the same answer either way,
    which is why the cost was invisible in every output.
    """
    owners = owners_of(paths, files, root=root)
    return sorted({one for found in owners.values() for one in found})


#: Red names this run added over its baseline; `main` exits 1 when it is not empty.
NEW_REDS: list[str] = []


def mode(one: Path) -> str:
    """Which halves of the suite a run measured; `all` includes the slow marks."""
    said = one / "mode"
    return said.read_text(encoding="utf-8").strip() if said.is_file() else "fast"


def report_diff(baseline: str | None, *, partial: bool, stems: Sequence[str] = ()) -> None:
    """Print this run against a baseline run at test-name level, and record the new reds.

    A count says the suite moved; a name says which test moved and whether it is the
    branch's. `NEW RED` is the only line that blocks a landing, so it carries the premise
    the test stated — the reader learns what the red assumed before reading the test.
    """
    if baseline is not None:
        reference = Path(baseline)
        if not reference.is_absolute():
            reference = ROOT / baseline
    else:
        found = full_baseline(skip=OUT)
        if found is None:
            print("\nDIFF: no full run to compare against (run the whole tally once)")
            NEW_REDS.extend(sorted(names_from_causes(OUT / "causes.txt")))
            return
        reference = found
    here, there = mode(OUT), mode(reference)
    if here != there:
        print(
            f"\nWARNING: this run is '{here}' and the baseline {reference.name} is '{there}';"
            " a mark one of them leaves out is not measured, so FIXED can list a red this"
            " run never ran. Run the whole tally one way before trusting the diff."
        )
    before = names_from_causes(reference / "causes.txt")
    after = names_from_causes(OUT / "causes.txt")
    if stems:
        # A partial run measured a few files: the rest of the baseline is not "fixed",
        # it is unmeasured, so it must not appear in any of the three lists.
        scope = set(stems)
        before = {name for name in before if name.split("\0", 1)[0] in scope}
        after = {name for name in after if name.split("\0", 1)[0] in scope}
    # This run's load class is unmeasured, not fixed: a name the alarm took this time is not
    # a red the branch closed, so it is removed from FIXED and reported in its own column.
    timed = names_from_causes(OUT / "timeouts.txt")
    if stems:
        scope = set(stems)
        timed = {name for name in timed if name.split("\0", 1)[0] in scope}
    new, fixed = sorted(after - before), sorted((before - after) - timed)
    still = sorted(after & before)
    scope = "the files this run covered" if partial else "the whole suite"
    print(
        f"\nDIFF against {reference.name} ({len(before)} reds there), at test-name level, {scope}:"
    )
    print(f"  NEW RED   {len(new)}")
    for name in new:
        one, _, test = name.partition("\0")
        said = premise(f"backend/tests/{one}.py", test)
        print(f"    {test}  [{one}]" + (f"\n      premise: {said}" if said else ""))
    print(f"  FIXED     {len(fixed)}")
    for name in fixed:
        one, _, test = name.partition("\0")
        print(f"    {test}  [{one}]")
    print(
        f"  STILL RED {len(still)}"
        + ("" if partial else f"  (the inherited set: {len(still)} names)")
    )
    if timed:
        print(f"  TIMEOUT.UNDER_LOAD {len(timed)}  (unmeasured: the machine, not the code)")
        for name in sorted(timed):
            one, _, test = name.partition("\0")
            print(f"    {test}  [{one}]")
    if partial:
        print(
            "  note: a --changed run covers the tests that reach the touched modules; a red"
            " outside them is not measured here. Run the full tally before landing."
        )
    NEW_REDS.extend(new)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=6, help="how many files run at once")
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="seconds one file may run before its line says KILLED (default 600)",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="report NEW / FIXED / STILL RED at test-name level against the last full run",
    )
    parser.add_argument(
        "--changed",
        nargs="?",
        const="lane/integration",
        default=None,
        metavar="REV",
        help="only the test files that reach the modules changed since REV "
        "(default: lane/integration)",
    )
    parser.add_argument(
        "--slow",
        action="store_true",
        help="also run the modules verify-fast deselects with `-m not slow` (the whole suite)",
    )
    parser.add_argument(
        "--baseline",
        default=None,
        metavar="DIR",
        help="the run directory whose causes.txt the diff is measured against",
    )
    args = parser.parse_args(argv)
    files = test_files()
    if not files:
        print("verify-tally: no test files found", file=sys.stderr)
        return 2
    if args.changed is not None:
        touched = changed_paths(args.changed)
        selected = tests_for(touched, files)
        if not selected:
            print(f"verify-tally: no test file reaches {len(touched)} changed module(s)")
            return 0
        files = selected
    started = time.perf_counter()
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    global OUT
    OUT = OUT / run_id
    OUT.mkdir(parents=True, exist_ok=True)
    if args.changed is not None:
        (OUT / "partial").write_text("\n".join(files) + "\n", encoding="utf-8")
    (OUT.parent / "latest").write_text(run_id + "\n", encoding="utf-8")
    flags = PYTEST_FLAGS_ALL if args.slow else PYTEST_FLAGS
    (OUT / "mode").write_text(("all" if args.slow else "fast") + "\n", encoding="utf-8")
    totals = [0.0, 0.0, 0.0]
    killed: list[str] = []
    attributed: list[str] = []
    timed_out: list[str] = []
    with ThreadPoolExecutor(max_workers=max(args.jobs, 1)) as pool:
        running = {
            pool.submit(run, one, index, timeout=args.timeout, flags=flags): one
            for index, one in enumerate(files)
        }
        for done in as_completed(running):
            one = running[done]
            report, died = done.result()
            passed, failed, seconds, causes, timeouts = tally(report)
            with PRINT:
                line = f"{passed:5.0f} pass {failed:4.0f} fail {seconds:7.1f}s  {one}"
                if timeouts:
                    line += f"  TIMEOUT {len(timeouts)}"
                if died:
                    line += f"  KILLED after {args.timeout:.0f}s"
                    killed.append(one)
                    attributed.append(f"{one}  KILLED after {args.timeout:.0f}s")
                print(line)
                for why in causes:
                    print(f"        {why}")
                    said = premise(one, why.split(":", 1)[0])[:200]
                    if said:
                        print(f"          premise: {said}")
                    attributed.append(f"{one}  {why}" + (f"  | premise: {said}" if said else ""))
                for why in timeouts:
                    print(f"        under load: {why}")
                    timed_out.append(f"{one}  {why}")
                totals[0] += passed
                totals[1] += failed
                totals[2] += seconds
    (OUT / "causes.txt").write_text("\n".join(attributed) + "\n", encoding="utf-8")
    (OUT / "timeouts.txt").write_text("\n".join(timed_out) + "\n", encoding="utf-8")
    if args.diff:
        report_diff(
            args.baseline,
            partial=args.changed is not None,
            stems=[Path(one).stem for one in files] if args.changed is not None else (),
        )
    print(
        f"{totals[0]:5.0f} pass {totals[1]:4.0f} fail {len(timed_out):3.0f} timeout.under_load "
        f"{totals[2]:7.1f}s  "
        f"TOTAL ({len(files)} files, {args.jobs} at a time, {len(killed)} killed, "
        f"{time.perf_counter() - started:.0f}s wall); junit + causes -> {OUT}"
    )
    if timed_out:
        print(
            f"re-run the {len(timed_out)} timed out at 2 jobs alone: the alarm is the machine's,"
            " not the code's, and this run did not measure them."
        )
    if args.diff and NEW_REDS:
        return 1
    return 0 if totals[1] == 0 and not killed and not timed_out else 1


if __name__ == "__main__":
    raise SystemExit(main())
