"""Repeat-run test files and report the nodes whose outcome varies between runs.

A node that passes in one process and fails in another is a coin flip, and a suite that hides one
is a suite whose green means less than it claims. This runs each file `--runs` times, one pytest
process per (run, file), on its own cloned database, with the node order shuffled and a fresh
`PYTHONHASHSEED`, then prints the per-node pass counts. A varying node exits non-zero.

    uv run python scripts/flake_hunt.py --runs 10 backend/tests/test_a.py backend/tests/test_b.py

    # in a gate or a lane, on a private database per run, inside a bounded run:
    TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea_test \\
      uv run python scripts/flake_hunt.py --runs 10 --jobs 6 --cap-seconds 480 \\
      --db-template tea_flake_tpl --files backend/tests/test_a.py

Databases. With `--db-template T` every run clones `T` (which must be migrated to this checkout's
Alembic head -- the script says so and stops when it is not) and drops its clone in a `finally`, so
a crashed run leaves no database behind and the next sweep cannot collide with it. Without a
template there is nothing to clone: every run shares `TEST_DATABASE_URL` and the script says so in
one line rather than implying an isolation it did not deliver. SIGTERM is turned into an exception
so the drop still runs when memguard or a CI timeout ends the sweep; SIGKILL cannot be caught, and
a clone it leaves costs disk but never collides, because the name carries the pid. Create the
template once:

    createdb tea_flake_tpl
    DATABASE_DIRECT_URL=postgresql://dailytea:dailytea@localhost:5432/tea_flake_tpl \\
      uv run python scripts/migrate.py

Statistical limits -- read these before believing a green sweep. With `--runs N` and a flake that
fails `p` of the time, the chance this detects it is `1 - (1-p)^N - p^N`: about 65% at a 10%-per-run
flake and 40% at 5% for the default `--runs 10`. So "unstable nodes: 0" means *no evidence of
variation*, never proof of determinism: roughly a third of 10% flakes survive a 10-run sweep, and
more than half of 5% flakes do. Raise `--runs` to raise power (20 runs: ~88% at 10%).

What it cannot see, even with many runs: variance that needs another process to write (an xdist
worker, a worker thread), a specific leftover row or database state, or a wall-clock/network
threshold wider than the machine's current mood. It shuffles node order within a file, so
order-dependence *between* nodes of one file is in scope; order-dependence between files is not.

Proof the instrument still works, in seconds: `--selftest` runs the pipeline on two generated files
and requires the coin flip to be reported unstable and the deterministic file (one test that always
passes, one that is always red) not to be. Run it after any edit to this file. A 50/50 coin escapes
`N` runs with probability `2 * 0.5^N` (0.78% at 8, the selftest's N), so the selftest takes two
independent attempts: a working instrument fails it with probability about `0.0078^2 = 6e-5`.

Run a real sweep under `harness-local/agent-workflow/memguard.sh <limit_mb> <timeout_s>`: `--jobs 6`
holds six pytest processes, and a 20-file sweep is ~4000 MB. `--cap-seconds` bounds the wall clock.
Measured warm: ~0.35 s per file per run for a database-free file, ~2.4 s for a six-node database
file (dominated by the child's interpreter and fixture setup, not by the 0.15 s clone); the first
run after a dependency change is several times that.

Exit codes: 0 no node varied; 1 a node varied (the finding); 2 the sweep could not measure anything
(bad usage, no nodes collected, template drift, no database server, every run failed); 3 the
selftest failed, so do not trust the instrument.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import random
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.engine import URL

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND = REPO_ROOT / "backend"
# The verdict half is a sibling module. Imported through `scripts.` because this file is run both
# as a script (`sys.path[0]` is then `scripts/`) and imported by its tests, and pyrefly resolves
# the dotted form from the project root without widening the shared search path in pyproject.
sys.path.insert(0, str(REPO_ROOT))

from scripts.flake_report import (  # noqa: E402 - after REPO_ROOT, which it needs
    EXIT_NO_MEASUREMENT,
    EXIT_STABLE,
    Histories,
    Swept,
    file_of,
    is_unstable,
    tally,
    verdict,
)

#: Where this invocation keeps its reports. `FLAKE_WORK` is the ancestor's name, kept so a
#: concurrent runner can keep its batch somewhere it can find afterwards.
DEFAULT_WORK = Path(
    os.environ.get("FLAKE_WORK") or "/tmp/flake-hunt"  # noqa: S108 - reports outlive a session
)

#: `uv` on PATH is the point: the child runs on this project's interpreter, not whatever `python`
#: means in the caller's shell. Every argv below is built here, and no shell is ever involved.
PYTEST = ["uv", "run", "pytest"]

EXIT_BROKEN_INSTRUMENT = 3

#: Runs per file in `--selftest`. A 50/50 coin is missed `2 * 0.5^N` of the time: 0.78% at 8.
SELFTEST_RUNS = 8
SELFTEST_ATTEMPTS = 2


class UsageError(Exception):
    """The sweep cannot start; the message tells the operator what to change."""


@dataclass(frozen=True)
class Run:
    """One pytest process: what each of its nodes did, how long it took, where its report is."""

    states: dict[str, tuple[str, str]]
    seconds: float
    report: Path


# --- Where things live --------------------------------------------------------


def work_dir(base: Path) -> Path:
    """This invocation's own directory under `base`.

    The batch that was lost was lost to two runners writing one report name into one directory:
    the second overwrote the first and nobody noticed until it was needed. The pid makes the
    directory unique per invocation, and `report_path` repeats it in the file name, so neither a
    shared `--work` nor a leftover from a dead run can collide.
    """
    path = base / f"run-{os.getpid()}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def report_path(work: Path, iteration: int, index: int) -> Path:
    """Where one run writes its junit report: unique per invocation, run and file."""
    return work / f"{os.getpid()}-{iteration}-{index}.xml"


def db_server() -> Any:
    """The repo's one owner of scratch databases (`backend/tests/db_server.py`).

    Imported late and by **path**, because the name is ambiguous: `backend/tests` and
    `harness/tests` both import as `tests` (the root `conftest.py` exists for that reason), so
    `from tests import db_server` reads whichever tree was imported first and raises
    `ImportError` in a session that holds both — which is exactly what `make verify-fast` runs.
    `db_server.py` imports nothing from its own package, so one file by path is the whole module.
    """
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    name = "tdt_backend_db_server"
    loaded = sys.modules.get(name)
    if loaded is not None:
        return loaded
    path = BACKEND / "tests" / "db_server.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover - a missing file is a setup error
        raise ImportError(f"no module at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def server_url(explicit: str | None) -> URL:
    """The Postgres server scratch databases live on.

    Deliberately not the app's `DATABASE_URL`: creating and dropping databases on the server a
    live paper runs on is not a thing to do by accident, so the test URL is the default and
    `--server-url` is how you say otherwise.
    """
    from sqlalchemy.engine import make_url

    raw = explicit or db_server().configured_test_url()
    if not raw:
        raise UsageError(
            "no database server: pass --server-url, or set TEST_DATABASE_URL "
            "(the test database's server is where scratch databases are made)"
        )
    url = make_url(raw)
    if not db_server().is_local(url):
        raise UsageError(f"refusing to create databases on {url.host}: not this machine")
    return url


def create_scratch(server: URL, name: str, template: str | None) -> None:
    """Create `name` on `server`, as a copy of `template` when given."""
    db_server().create_database(server, name, template)


def drop_scratch(server: URL, name: str) -> None:
    """Drop `name` on `server`, disconnecting anyone left on it."""
    db_server().drop_database(server, name)


def guard_template(server: URL, template: str) -> None:
    """Refuse a template that is not at this checkout's Alembic head.

    A stale template fails 200 tests identically in every run: the sweep would report "0 unstable"
    and mean "nothing was measured", which is the worst answer this tool can give.
    """
    module = db_server()
    try:
        module.require_database_at_head(server.set(database=template))
    except module.TestDatabaseDriftError as problem:
        raise UsageError(str(problem)) from problem


def scratch_name(iteration: int, index: int) -> str:
    """A database name no other invocation and no other run can be confused with."""
    return f"flake_{os.getpid()}_{iteration}_{index}"


def _stop_on_term(signum: int, frame: object) -> None:
    """Turn SIGTERM into an exception, so every `finally` that drops a database still runs.

    SIGTERM is how memguard and CI timeouts end a run, and a plain SIGTERM leaves the clone behind
    (proved: one `flake_<pid>_*` survived every time). SIGKILL cannot be caught, so a hard kill can
    still leave one; the name carries the pid and `create_database` replaces a leftover, so a
    stray clone costs disk and never a collision.
    """
    raise SystemExit(128 + signum)


def hook_termination() -> None:
    """Register the SIGTERM handler; `main` calls this before any database is created."""
    signal.signal(signal.SIGTERM, _stop_on_term)


def child_env(database_url: str | None, *, seed: int) -> dict[str, str]:
    """The environment one pytest child runs in.

    `PYTHONHASHSEED` is set per run because a hash-ordered flake otherwise survives every run of
    the sweep: the ancestor's docstring promised a fresh seed and never set one.
    """
    env = {**os.environ, "PYTHONHASHSEED": str(seed)}
    if database_url:
        env["TEST_DATABASE_URL"] = database_url
    return env


# --- Running ------------------------------------------------------------------


def collect(files: list[str]) -> dict[str, list[str]]:
    """Node ids per file, rebuilt against the paths we were given.

    pytest prints node ids relative to the rootdir it picked, which for a file it was handed by
    path is not a path we can run from the repo root. So collect one file at a time and put our
    own path in front of the names it prints.
    """
    found: dict[str, list[str]] = {}
    for one in files:
        out = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [*PYTEST, one, "--collect-only", "-q", "-p", "no:randomly"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        nodes = [
            f"{one}::{line.strip().split('::', 1)[1]}"
            for line in out.stdout.splitlines()
            if "::" in line
        ]
        if not nodes:
            print(f"nothing collected from {one}: {(out.stdout or out.stderr).strip()[-300:]}")
        else:
            found[one] = nodes
    return found


def run_pytest(
    order: list[str], env: dict[str, str], report: Path, timeout: float
) -> subprocess.CompletedProcess[str]:
    """One pytest process over `order`, writing its junit report to `report`.

    `timeout` is the whole sweep's budget: the cap is otherwise only checked *between* iterations,
    so a child that never returns would hang the sweep with nothing to show for it. A run that
    outlives the entire budget is certainly one, so bounding each child by it costs nothing.
    """
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        [*PYTEST, *order, "-q", "--no-header", f"--junitxml={report}"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def outcome(case: ET.Element) -> tuple[str, str]:
    """`(state, last line of the message)` for one junit case."""
    for child in case:
        if child.tag in ("failure", "error"):
            text = (child.get("message") or child.text or "").strip()
            lines = [line for line in text.splitlines() if line.strip()]
            return "failed", (lines[-1][:200] if lines else "")
        if child.tag == "skipped":
            return "skipped", (child.get("message") or "")[:120]
    return "passed", ""


def dotted_modules(file: str) -> list[str]:
    """Every way pytest can spell this file's module in `classname`, with and without packages.

    Keying on the bare method name is one bug (`TestA::test_same` and `TestB::test_same` in one
    file would share an outcome), and guessing where the module prefix ends is another: the same
    file is `test_repositories` under `--import-mode=prepend` and `backend.tests.test_repositories`
    under the repo's `importlib` mode, which read as six nodes "missing" until this existed.
    """
    parts = Path(file).with_suffix("").parts
    return [".".join(parts[start:]) for start in range(len(parts))]


def states_from(report: Path, file: str, nodes: list[str]) -> dict[str, tuple[str, str]]:
    """Each node's outcome in one junit report; `missing` when the report does not name it."""
    cases = {
        (case.get("classname") or "", case.get("name") or ""): outcome(case)
        for case in ET.parse(report).iter("testcase")  # noqa: S314 - our own pytest wrote it
    }
    modules = dotted_modules(file)
    found: dict[str, tuple[str, str]] = {}
    for node in nodes:
        *klass, name = node.split("::")[1:]
        classnames = [f"{module}.{'.'.join(klass)}" if klass else module for module in modules]
        found[node] = next(
            (cases[(one, name)] for one in classnames if (one, name) in cases),
            ("missing", ""),
        )
    return found


def run_once(
    nodes: list[str],
    *,
    iteration: int,
    index: int,
    work: Path,
    server: URL | None,
    template: str | None,
    seed: int = 0,
    cap_seconds: float = 480.0,
) -> Run:
    """One process, one private database (when there is a server), one shuffled node order."""
    name = scratch_name(iteration, index)
    try:
        # Inside the `try`: created outside it, a SIGTERM in the gap leaves the clone orphaned.
        if server is not None:
            create_scratch(server, name, template)
        order = list(nodes)
        rng = random.Random(f"{seed}:{iteration}:{index}")  # noqa: S311 - order, not crypto
        rng.shuffle(order)
        url = db_server().worker_url(server, name) if server is not None else None
        env = child_env(url, seed=rng.randrange(2**32))
        report = report_path(work, iteration, index)
        started = time.perf_counter()
        run_pytest(order, env, report, cap_seconds)
        seconds = time.perf_counter() - started
        file = nodes[0].split("::", 1)[0]
        if not report.is_file():
            silent = ("no-report", "pytest wrote no report: a collection error or a crash")
            return Run(dict.fromkeys(nodes, silent), seconds, report)
        return Run(states_from(report, file, nodes), seconds, report)
    finally:
        # Every path, including a timeout or a KeyboardInterrupt: a clone that outlives its run
        # collides with the next sweep and eats disk on a laptop.
        if server is not None:
            drop_scratch(server, name)


def _guarded(
    nodes: list[str],
    iteration: int,
    index: int,
    *,
    work: Path,
    server: URL | None,
    template: str | None,
    seed: int,
    cap_seconds: float,
) -> Run:
    """`run_once`, with a timeout turned into evidence instead of ending the sweep."""
    try:
        return run_once(
            nodes,
            iteration=iteration,
            index=index,
            work=work,
            server=server,
            template=template,
            seed=seed,
            cap_seconds=cap_seconds,
        )
    except subprocess.TimeoutExpired:
        stalled = ("timeout", "this run exceeded the sweep's time budget")
        return Run(dict.fromkeys(nodes, stalled), 0.0, report_path(work, iteration, index))


def sweep(
    files: list[str],
    *,
    runs: int,
    jobs: int,
    work: Path,
    server: URL | None,
    template: str | None,
    seed: int,
    cap_seconds: float,
) -> Swept:
    """Run every file `runs` times and collect each node's history."""
    by_file = collect(files)
    if not by_file:
        raise UsageError("no nodes collected: nothing to hunt")
    histories: Histories = {node: [] for group in by_file.values() for node in group}
    messages: dict[str, str] = {}
    seconds: dict[str, float] = {}
    started = time.perf_counter()
    done = 0
    capped = False
    for iteration in range(runs):
        elapsed = time.perf_counter() - started
        # The first iteration is the yardstick: the rest cannot be predicted from it alone.
        if iteration and elapsed + cap_seconds / runs > cap_seconds:
            capped = True
            break
        plan = [(group, iteration, index) for index, group in enumerate(by_file.values())]
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            outcomes = list(
                pool.map(
                    lambda job: _guarded(
                        *job,
                        work=work,
                        server=server,
                        template=template,
                        seed=seed,
                        cap_seconds=cap_seconds,
                    ),
                    plan,
                )
            )
        for (group, _, _), ran in zip(plan, outcomes, strict=True):
            file = group[0].split("::", 1)[0]
            seconds[file] = seconds.get(file, 0.0) + ran.seconds
            for node in group:
                state, why = ran.states[node]
                histories[node].append((iteration, state))
                if why:
                    messages[f"{node} [{state}]"] = why
        done += 1
    if capped:
        print(
            f"stopping at the {cap_seconds:g}s cap after {done} of {runs} runs: read the "
            "detection power below for the smaller N you actually got"
        )
    return Swept(histories, messages, seconds, done, capped)


# --- The positive control -----------------------------------------------------

COIN_PROBE = '''\
"""A 50/50 draw: nothing decides this test's outcome but the draw, so a working hunter flags it."""

import random


def test_coin():
    assert random.random() < 0.5
'''

FIXED_PROBE = '''\
"""Deterministic in both directions: a sweep must call this stable, and the red test red."""


def test_always_passes():
    assert True


def test_always_fails():
    assert False, "red in every run: a failure, not a flake"
'''


def selftest(work: Path) -> int:
    """Prove the instrument before believing it: the coin flagged, the fixed file not.

    A 50/50 coin escapes `SELFTEST_RUNS` runs with probability `2 * 0.5^N`, so one negative
    attempt is not a verdict; two attempts make a working instrument fail this about 6e-5 of the
    time, which is cheap enough that a red here is worth investigating as a real defect.
    """
    probes = work / "probe"
    probes.mkdir(parents=True, exist_ok=True)
    coin = probes / "test_coin.py"
    fixed = probes / "test_fixed.py"
    coin.write_text(COIN_PROBE, encoding="utf-8")
    fixed.write_text(FIXED_PROBE, encoding="utf-8")
    files = [str(coin), str(fixed)]
    print(f"selftest: {SELFTEST_RUNS} runs x {len(files)} files, work {work}")
    for attempt in range(1, SELFTEST_ATTEMPTS + 1):
        started = time.perf_counter()
        swept = sweep(
            files,
            runs=SELFTEST_RUNS,
            jobs=len(files),
            work=work,
            server=None,
            template=None,
            seed=attempt,
            cap_seconds=300.0,
        )
        seconds = time.perf_counter() - started
        flagged = [
            node
            for node, history in swept.histories.items()
            if file_of(node) == str(coin) and is_unstable(history)
        ]
        quiet = [
            node
            for node, history in swept.histories.items()
            if file_of(node) == str(fixed) and is_unstable(history)
        ]
        print(
            f"  attempt {attempt} in {seconds:.1f}s: coin "
            + ("flagged (" + tally(swept.histories[flagged[0]]) + ")" if flagged else "NOT flagged")
        )
        for node in sorted(n for n in swept.histories if file_of(n) == str(fixed)):
            print(f"    {node}  {tally(swept.histories[node])}")
        if flagged and not quiet:
            print(f"selftest ok: coin flagged on attempt {attempt}, {fixed.name} stable")
            return EXIT_STABLE
        if quiet:
            print(
                f"selftest FAILED: {quiet[0]} is deterministic, and the hunter called it "
                "unstable -- the instrument is broken, do not trust a sweep"
            )
            return EXIT_BROKEN_INSTRUMENT
    print(
        f"selftest FAILED: the coin was not flagged in {SELFTEST_ATTEMPTS} attempts. A working "
        f"instrument does that {2 * 0.5**SELFTEST_RUNS:.4f}^2 of the time, so this is a defect "
        "until proven otherwise"
    )
    return EXIT_BROKEN_INSTRUMENT


# --- CLI ----------------------------------------------------------------------


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Repeat-run test files and report nodes whose outcome varies.",
    )
    parser.add_argument("--files", nargs="+", metavar="FILE", help="test files to hunt")
    parser.add_argument("--runs", type=int, default=10, help="processes per file (default 10)")
    parser.add_argument("--jobs", type=int, default=6, help="files run at once (default 6)")
    parser.add_argument("--db-template", metavar="DB", help="clone this database for each run")
    parser.add_argument("--server-url", metavar="URL", help="the server scratch databases live on")
    parser.add_argument("--work", metavar="DIR", default=str(DEFAULT_WORK), help="reports root")
    parser.add_argument("--seed", type=int, help="shuffle seed, printed and reproducible")
    parser.add_argument(
        "--cap-seconds", type=float, default=480.0, help="wall-clock budget (default 480)"
    )
    parser.add_argument("--selftest", action="store_true", help="prove the instrument, seconds")
    args = parser.parse_args(argv)
    if not args.selftest and not args.files:
        parser.error("--files is required unless --selftest")
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    return args


def main(argv: list[str] | None = None) -> int:
    # A sweep can run for minutes with its output redirected. Line buffering is what makes the
    # banner and each finding visible while it happens, instead of only after it is interrupted.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    args = parse(argv)
    hook_termination()
    work = work_dir(Path(args.work))
    if args.selftest:
        return selftest(work)
    try:
        server = None
        if args.db_template or args.server_url:
            server = server_url(args.server_url)
            if args.db_template:
                guard_template(server, args.db_template)
        else:
            print(
                "note: no --db-template, so every run shares TEST_DATABASE_URL and one run can "
                "leave rows the next one sees; pass --db-template for a private database per run"
            )
        seed = args.seed if args.seed is not None else random.SystemRandom().randrange(10**6)
        print(f"{len(args.files)} files, {args.runs} runs, seed {seed}")
        print(f"work {work}")
        started = time.perf_counter()
        swept = sweep(
            args.files,
            runs=args.runs,
            jobs=args.jobs,
            work=work,
            server=server,
            template=args.db_template,
            seed=seed,
            cap_seconds=args.cap_seconds,
        )
    except UsageError as problem:
        print(f"flake hunt cannot run: {problem}")
        return EXIT_NO_MEASUREMENT
    return verdict(swept, stopped_at=time.perf_counter() - started)


if __name__ == "__main__":
    sys.exit(main())
