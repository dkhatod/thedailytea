"""Repository-wide test setup.

Lives at the root, not in harness/tests/, because pytest imports a conftest as
part of its directory's module. `backend/tests/conftest.py` and
`harness/tests/conftest.py` both resolved to `tests.conftest`, so running the
two trees together raised "Plugin already registered under a different name"
even though each passed alone. A root module is named `conftest` and cannot
collide with either.
"""

import faulthandler
import os
import signal
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

import pytest

#: This checkout, from this file: `scripts/` is a package, and importing it needs the root.
ROOT = Path(__file__).resolve().parent

IDENTITY = "[user]\n\tname = Harness Test\n\temail = harness@example.com\n"
#: Per-test guard: an xdist worker pays one ~60 s corpus read plus a heavy compose;
#: faulthandler dumps its stack at 60 s. `slow` is the explicit allowance.
#: `TDTOBS_TEST_TIMEOUT_SECONDS` is an internal probe override, not a reader setting.
DEFAULT_TIMEOUT_S = 300.0
# why: 1.59x the 566 s worst measured slow test, inside the 1200 s owner cap · harness/test owner
SLOW_TIMEOUT_S = 900.0

# --- a stuck test says which test it is ---------------------------------------
#
# Two dumps, in this order, and they are not duplicates:
#   60 s  this module's watchdog. It prints `nodeid · phase · elapsed · sample`, then every
#         thread's stack, and repeats every 60 s *within* the phase. It prints and does not
#         kill: an honest slow test survives being named.
#   120 s pytest's built-in `faulthandler_timeout` (pyproject.toml), armed by pytest itself
#         per test with `faulthandler_exit_on_timeout = true`. It is C-level, so it also
#         dumps while a C call holds the GIL - the one case a Python watchdog cannot see -
#         and it is unnamed, which is why the 60 s line comes first.
#
# Before 13 Dec 2026 only the second one existed: single-shot and unnamed. A lane lost 20
# minutes auditing `page_end.py` because the dump read `dataclasses._replace` and
# `<invalid frame>` and named no test at all. TDTOBS_FAULTHANDLER_SECONDS (a probe parameter, not a
# reader setting) overrides the period; a value <= 0 disables this dump and leaves the
# 120 s backstop alone.
FAULTHANDLER_SECONDS = 60.0

#: The test whose phase is running, for the watchdog to read. Cleared between tests.
_STUCK: dict[str, Any] = {"nodeid": "", "phase": "", "started": 0.0, "dumps": 0, "fd": 2}
_WATCHDOG: dict[str, Any] = {"stop": None, "thread": None}
#: Nodes that ran with no per-test SIGALRM alarm, and why: nodeid -> reason.
_EXEMPT: dict[str, str] = {}


def _mark(item: pytest.Item, phase: str) -> None:
    """Publish the step the watchdog names, and restart its window for this phase."""
    _STUCK.update(nodeid=item.nodeid, phase=phase, started=time.monotonic(), dumps=0)


def _dump(state: dict[str, Any], sample: int, elapsed: float) -> None:
    """Name the step, then dump every thread's stack where the built-in dump goes."""
    header = (
        f"=== stuck test: nodeid={state['nodeid']} phase={state['phase'] or '?'} "
        f"elapsed={elapsed:.0f}s sample={sample} pid={os.getpid()} ===\n"
    )
    fd = state["fd"]
    with suppress(OSError):
        os.write(fd, header.encode("utf-8", "replace"))
    with suppress(Exception):
        faulthandler.dump_traceback(file=fd, all_threads=True)


def _watchdog(period: float, stop: threading.Event) -> None:
    while not stop.wait(min(period, 0.5)):
        state = dict(_STUCK)
        if not state["nodeid"]:
            continue
        elapsed = time.monotonic() - state["started"]
        due = int(elapsed // period)
        if due <= state["dumps"]:
            continue
        _STUCK["dumps"] = due
        _dump(state, due, elapsed)


def _stderr_fd(config: pytest.Config) -> int:
    """pytest's own dump fd, so both dumps land where a reader looks for them.

    `sys.stderr` may be replaced or closed by the time a test hangs, and
    `_pytest.faulthandler` keeps a `dup` for exactly this reason; reusing its stash keeps
    the named dump and the 120 s backstop in one place instead of two.
    """
    with suppress(Exception):
        from _pytest.faulthandler import fault_handler_stderr_fd_key

        fd = config.stash.get(fault_handler_stderr_fd_key, None)
        if isinstance(fd, int):
            return fd
    with suppress(Exception):
        return os.dup(2)
    return 2


def _capacity_profile():
    """`harness.core.capacity_profile`, imported the way the rest of this file imports `scripts`.

    `ROOT` goes on `sys.path` first: pytest's importlib mode does not put the rootdir there, and a
    module that is not importable turns one lane's capacity defect into every test erroring at
    collection. So the import is lazy and swallowed -- a clamp that cannot be read is a clamp that
    does not apply, which `make capacity-report` prices and `make reap` bounds.
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from harness.core.capacity_profile import load_profile

    return load_profile()


def _profile():
    """The rung this run is under, or `None` when the module is not on this tree at all.

    Two failures that used to look identical, and no longer may:

    * **the module is absent** (`ImportError`) -- a clamp that cannot be read does not apply, and a
      lane without this module still gets to run its tests;
    * **the rung is malformed** (`ValueError`) -- `max_njobs = "two"` raised here, the old
      `suppress(Exception)` swallowed it, the hook answered `None`, and xdist read that as "leave
      `-n auto` alone". One typo turned the clamp off and printed nothing, which is §64's sixth
      defect: a bad config must refuse, because the only thing "ignore it" can widen is the run.
      `pytest.UsageError` is pytest's own channel for that: exit 4, the message on stderr, no
      collection and no workers.
    """
    try:
        return _capacity_profile()
    except ImportError:
        return None
    except (TypeError, ValueError) as malformed:
        raise pytest.UsageError(f"capacity profile: {malformed}") from malformed


def nproc_capacity() -> int:
    """Cores this machine has -- what `-n auto` asked for before the profile clamped it."""
    with suppress(Exception):
        from harness.core.capacity_profile import nproc

        return nproc()
    return os.cpu_count() or 1


def pytest_xdist_auto_num_workers(config: pytest.Config) -> int | None:
    """`-n auto` / `-n logical` resolve to the profile's width, not to one worker per core.

    This hook is xdist's own extension point and fires before `config.option.tx` is built, so it is
    the only place `-n auto` can be corrected without rewriting an argv another process already
    read. `None` leaves xdist's answer alone: a rung that names no width (`ci`) does not clamp, and
    a profile that cannot be read is not a reason to refuse work.
    """
    profile = _profile()
    if profile is None:
        return None
    limit = profile.width
    if limit is None:
        return None
    cores = nproc_capacity()
    if cores > limit:
        with suppress(Exception):
            from harness.core.capacity_profile import workers_line

            print(workers_line(profile, cores, limit), file=sys.stderr)  # noqa: T201 - the proof
    return limit


def _clamp_xdist(config: pytest.Config) -> None:
    """Clamp an explicit `-n 18` at the profile's width and say so once.

    `-n auto` is caught by `pytest_xdist_auto_num_workers` above; an explicit count survives it, so
    a lane that typed `-n 18` on a two-worker rung is still eighteen processes unless this runs.
    A worker never prints: it inherits its master's width, so a line here would appear N times and
    read as N clamps.
    """
    if getattr(config, "workerinput", None) is not None:
        return
    profile = _profile()
    if profile is None:
        return
    with suppress(Exception):
        from harness.core.capacity_profile import clamp_workers, workers_line

        wanted = getattr(config.option, "numprocesses", None)
        # One width for both answers: pyrefly could not prove `wanted` was an int at the print
        # below (it is guarded six lines up, but the early `return` sits between), and `int(None)`
        # is a TypeError waiting for the run where clamp_workers caps a non-int.
        width = wanted if isinstance(wanted, int) else 0
        total, capped = clamp_workers(width, profile)
        if not capped:
            return
        config.option.numprocesses = total
        config.option.maxprocesses = total
        config.option.tx = ["popen"] * total  # xdist rebuilt it from the count it was given
        print(workers_line(profile, abs(width), total), file=sys.stderr)  # noqa: T201 - ditto


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    _clamp_xdist(config)
    period = float(os.environ.get("TDTOBS_FAULTHANDLER_SECONDS", FAULTHANDLER_SECONDS))
    if period <= 0:
        return
    _STUCK["fd"] = _stderr_fd(config)
    _WATCHDOG["stop"] = threading.Event()
    _WATCHDOG["thread"] = threading.Thread(
        target=_watchdog, args=(period, _WATCHDOG["stop"]), name="tdt-stuck-test", daemon=True
    )
    _WATCHDOG["thread"].start()


def pytest_unconfigure(config: pytest.Config) -> None:
    stop = _WATCHDOG.get("stop")
    if stop is not None:
        stop.set()
    thread = _WATCHDOG.get("thread")
    if thread is not None:
        thread.join(timeout=1)
    _WATCHDOG.update(stop=None, thread=None)


def _is_slow(item: pytest.Item) -> bool:
    """The one `slow` predicate: the SIGALRM exemption and the longer body deadline share it."""
    return item.get_closest_marker("slow") is not None


def _effective_body_timeout(config: pytest.Config) -> str:
    """The pytest-timeout deadline the session line reports for an unmarked body."""
    timeout = config.getvalue("timeout")
    if timeout is None:
        env = os.environ.get("PYTEST_TIMEOUT")
        timeout = env if env else config.getini("timeout")
    if not timeout:
        return "disabled"
    seconds = float(timeout)
    return f"{seconds:g} s" if seconds > 0 else "disabled"


def _no_timeout_reason(item: pytest.Item, seconds: float) -> str | None:
    """Why this node gets no per-test SIGALRM alarm, or None when it is armed."""
    if seconds <= 0:
        return f"TDTOBS_TEST_TIMEOUT_SECONDS={seconds:g}"
    if _is_slow(item):
        return "slow"
    if threading.current_thread() is not threading.main_thread():
        return "not the main thread"
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None):
    """Fail a test after its timeout with its node id; restore the signal handler."""
    seconds = float(os.environ.get("TDTOBS_TEST_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_S))
    reason = _no_timeout_reason(item, seconds)
    if reason is not None:
        # Recorded, not silent: "no timeout fired" must never read as "no timeout existed".
        _EXEMPT[item.nodeid] = reason
    previous: Any = None
    old_timer: tuple[float, float] = (0.0, 0.0)
    if reason is None:

        def expire(_signum: int, _frame: object) -> None:
            raise TimeoutError(f"{item.nodeid} timed out after {seconds:g}s")

        previous = signal.signal(signal.SIGALRM, expire)
        old_timer = signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        if previous is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
            if old_timer[0]:
                signal.setitimer(signal.ITIMER_REAL, *old_timer)
        _STUCK["nodeid"] = ""


def pytest_runtest_setup(item: pytest.Item) -> None:
    _mark(item, "setup")


def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None = None) -> None:
    _mark(item, "teardown")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """One line saying which nodes had no per-test alarm, so a silent guard is not a guard.

    The alarm above exempts `slow` items, a disabled guard and a worker thread - all
    silently until now. A lane auditing a 12-minute corpus run read "no timeout fired" as
    "no timeout existed" and found `pytest-timeout` (body only) only by reading
    pyproject.toml. The printed deadline is the effective one for unmarked items:
    `--timeout`, then `PYTEST_TIMEOUT`, then the ini `timeout`, with `slow` items at
    `SLOW_TIMEOUT_S`. The count always prints; `-v` lists every node separately.
    """
    if not _EXEMPT:
        return
    nodes = sorted(_EXEMPT)
    reasons = ", ".join(sorted(set(_EXEMPT.values())))
    shown = ", ".join(nodes[:3]) + (f" +{len(nodes) - 3} more" if len(nodes) > 3 else "")
    plural = "node" if len(nodes) == 1 else "nodes"
    other = _effective_body_timeout(session.config)
    lines = [
        f"timeout guard: {len(nodes)} {plural} ran with no per-test alarm ({reasons}): {shown}",
        f"timeout guard: pytest-timeout still bounds the body ({SLOW_TIMEOUT_S:g} s for slow "
        f"items, {other} otherwise); the 60 s stack dump still names the node.",
    ]
    if session.config.option.verbose > 0:
        lines += [f"timeout guard:   {nodeid} - {_EXEMPT[nodeid]}" for nodeid in nodes]
    terminal = session.config.pluginmanager.get_plugin("terminalreporter")
    if terminal is not None:
        terminal.write_line("")  # the progress line may be unterminated
    for line in lines:
        if terminal is not None:
            terminal.write_line(line)
        else:
            sys.stderr.write(line + "\n")


@pytest.fixture(autouse=True, scope="session")
def _deterministic_git_identity(tmp_path_factory: pytest.TempPathFactory):
    """Give the suite a git identity that does not depend on the machine.

    The harness attributes a promotion to `git config user.name`. A developer
    machine has one; a CI runner does not, so `added_by` came out empty and
    validation reported a missing field instead of the real cause. Point git at
    a throwaway config so promotion, amend and usage tests see the same identity
    everywhere. Autouse: any test that promotes is affected.
    """

    base = tmp_path_factory.mktemp("gitconfig")
    config = base / "config"
    config.write_text(IDENTITY)
    system = base / "system"
    system.write_text("[core]\n\tautocrlf = false\n")

    patcher = pytest.MonkeyPatch()
    patcher.setenv("GIT_CONFIG_GLOBAL", str(config))
    patcher.setenv("GIT_CONFIG_SYSTEM", str(system))
    yield
    patcher.undo()


# --- a test body has to be able to fail --------------------------------------

#: The suite whose bodies a census in `backend/tests/assertions.py` accounts for.
BACKEND_TESTS = (Path(__file__).parent / "backend" / "tests").resolve()


def pytest_runtest_call(item: pytest.Item) -> None:
    """Fail a test whose body names no assertion form, before it runs.

    A body that cannot fail passes whatever the product does. The rule, the
    forms that count and the honest exceptions are in `backend/tests/assertions`,
    as is the frozen census that excuses today's bodies: this fails a *new* one,
    and `backend/tests/test_the_suite_can_fail.py` keeps the census honest.
    Imported in the hook, not at the top, because the `tests` package joins
    `sys.path` only when `backend/tests/conftest.py` is collected — and imported
    *after* the path check, because under `harness/tests` the name `tests` is a
    different package.
    """
    _mark(item, "call")
    if not isinstance(item, pytest.Function):
        return
    path = Path(str(item.path)).resolve()
    if not path.is_relative_to(BACKEND_TESTS):
        return
    # Only past this line: under `harness/tests` the name `tests` is *that* package,
    # which has no `assertions` module, so importing first failed every harness test.
    from tests.assertions import KNOWN_UNASSERTED, unasserted_reason_in

    name = item.function.__name__
    if f"{path.relative_to(BACKEND_TESTS)}::{name}" in KNOWN_UNASSERTED:
        return
    reason = unasserted_reason_in(path, name)
    if reason is not None:
        pytest.fail(reason, pytrace=False)


# --- a flaky test gets a deadline, not an exemption ---------------------------

#: Entries this run skipped, and entries this run let through because their date had passed.
#: Kept only to print the one line at the end: a skip is visible in `-rs`, but an expiry that
#: silently enforced itself would read as "the test got fixed".
_HELD: list[Any] = []
_EXPIRED: list[Any] = []


def _quarantine() -> Any:
    """`scripts/quarantine.py`, the ledger's one reader: the policy is there, not in this hook."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts import quarantine  # after ROOT is on sys.path

    return quarantine


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip a quarantined test while its entry holds, and never one day after it.

    `harness/quarantine.toml` (`TDTOBS_QUARANTINE` names another) is the ledger: nodeid, a reason
    and the date the exemption stops. A held entry becomes a *skip with that reason*, never a silent
    deselection, so `-rs` says what happened and where the entry lives. An entry past its date is
    not an exemption: the test runs here, and the session line says it did.

    A ledger that cannot be read refuses the run instead of being ignored. Ignoring it would
    un-quarantine everything quietly, which is the one failure direction that hides a flake.
    """
    for item in items:
        if _is_slow(item):
            item.add_marker(pytest.mark.timeout(SLOW_TIMEOUT_S))
    quarantine = _quarantine()
    try:
        ledger = quarantine.read()
    except quarantine.Refusal as refusal:
        raise pytest.exit(f"quarantine: {refusal}", returncode=2) from None
    if not ledger.entries:
        return
    today = quarantine.dt.date.today()
    for item in items:
        entry = ledger.for_node(item.nodeid)
        if entry is None:
            continue
        if entry.held(today):
            _HELD.append(entry)
            item.add_marker(pytest.mark.skip(reason=ledger.reason(entry)))
        else:
            _EXPIRED.append(entry)


# --- a red test names the next command ---------------------------------------
#
# A failing node ends the run with the question "what now?", and the tools that answer it are in
# `docs/harness/HEAD.md` - which nobody reads at 2 a.m. So the line appears
# where the reader already is, and only there: one line on red, none on green, none on skip (a
# pointer that is always there is a banner nobody reads). A node that also failed the run before is
# a *different* answer: hunt the flake rather than read about the file.
_FAILED: list[str] = []
#: The previous run's failures. `TDTOBS_NEXT_STEP_LEDGER` is a probe parameter, so a test never
#: reads or
#: writes the real one (`harness/tests/test_next_step.py`).
LEDGER = Path(os.environ.get("TDTOBS_NEXT_STEP_LEDGER", ROOT / ".cache" / "tdt-last-failures.txt"))


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """Remember each node that failed, in any phase, once (a failed teardown is red too)."""
    if report.failed and report.nodeid not in _FAILED:
        _FAILED.append(report.nodeid)


def _previous_failures() -> set[str]:
    """Node ids the run before left in the ledger; unreadable means none, never an error."""
    with suppress(OSError):
        return set(LEDGER.read_text().split())
    return set()


def _next_step_line() -> str | None:
    """The one command to type next: the file's brief, or the flake hunt for a repeat offender."""
    if not _FAILED:
        return None
    repeated = [node for node in _FAILED if node in _previous_failures()]
    with suppress(OSError):
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text("".join(f"{node}\n" for node in _FAILED))
    if repeated:
        one = [node.split("::")[0] for node in repeated][:2]
        return (
            f"next: make flake-test FLAKE_ARGS='--files {' '.join(one)} --runs 10'"
            f" - {repeated[0]} failed the previous run too"
        )
    files = list(dict.fromkeys(node.split("::")[0] for node in _FAILED))[:2]
    return f"next: uv run python harness/bin/observe brief {' '.join(files)}"


def pytest_terminal_summary(terminalreporter: Any) -> None:
    """At most two lines, each only when it is true: the ledger, then the next command."""
    _quarantine_line(terminalreporter)
    next_step = _next_step_line()
    if next_step is not None:
        terminalreporter.write_line(next_step)


def _quarantine_line(terminalreporter: Any) -> None:
    """One line: what the ledger did here. A quarantine nobody sees is an exemption."""
    if not (_HELD or _EXPIRED):
        return
    if _EXPIRED:
        shown = ", ".join(f"{one.nodeid} (expired {one.expires})" for one in _EXPIRED[:3])
        expired = f"{len(_EXPIRED)} expired and ran for real: {shown}"
    else:
        expired = "none expired"
    terminalreporter.write_line(
        f"quarantine: {len(_HELD)} held and skipped by its ledger date, {expired}"
    )
