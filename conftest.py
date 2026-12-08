"""Repository-wide test setup.

Lives at the root, not in harness/tests/, because pytest imports a conftest as
part of its directory's module. `backend/tests/conftest.py` and
`harness/tests/conftest.py` both resolved to `tests.conftest`, so running the
two trees together raised "Plugin already registered under a different name"
even though each passed alone. A root module is named `conftest` and cannot
collide with either.
"""

import os
import signal
import threading

import pytest

IDENTITY = "[user]\n\tname = Harness Test\n\temail = harness@example.com\n"
#: Per-test guard: an xdist worker pays one ~60 s corpus read plus a heavy compose;
#: faulthandler dumps its stack at 60 s. `slow` is the explicit allowance.
#: `TDT_TEST_TIMEOUT_SECONDS` is an internal probe override, not a reader setting.
DEFAULT_TIMEOUT_S = 300.0


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None):
    """Fail a test after its timeout with its node id; restore the signal handler."""
    seconds = float(os.environ.get("TDT_TEST_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_S))
    if seconds <= 0 or item.get_closest_marker("slow"):
        yield
        return
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def expire(_signum: int, _frame: object) -> None:
        raise TimeoutError(f"{item.nodeid} timed out after {seconds:g}s")

    previous = signal.signal(signal.SIGALRM, expire)
    old_timer = signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        if old_timer[0]:
            signal.setitimer(signal.ITIMER_REAL, *old_timer)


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
