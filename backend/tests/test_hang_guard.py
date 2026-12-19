"""The hang guard: a run that outlives its deadline ends, it does not wait.

`pytest-timeout` (pyproject `timeout`/`timeout_method`/`timeout_func_only`) is the
second, coarser guard beside the root conftest's SIGALRM alarm
(`test_per_test_timeout.py` owns that one). It is the only thing that reaches what
the alarm cannot: a test blocked inside a C call, or on a worker thread, where an
exception raised in Python never arrives. On expiry it dumps every thread's stack
and stops the process, which is what makes it a *hang* guard — and why it must
never be read as a performance budget.

The deadline lives in the ini, so these probes run real pytest in a scratch
directory below the repository root: that way the options under test are the ones
the suite actually inherits. `alarm` is the root conftest's limit (`0` = off), so
a probe measures one guard at a time.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / ".cache" / "pytest-hang-guard-probe"


def _run(
    source: str,
    *args: str,
    alarm: str = "0",
    extra: dict[str, str] | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one probe file with the shipped ini, plus `args` (a `-o` override)."""
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / "test_probe.py").write_text(source)
    selection = ["test_probe.py"]
    for name, text in (extra or {}).items():
        (PROBE / name).write_text(text)
        selection.append(name)
    environment = {**os.environ, "TDTOBS_TEST_TIMEOUT_SECONDS": alarm}
    environment.pop("PYTEST_TIMEOUT", None)
    environment.update(env or {})

    # `args` come from the test bodies below, never from a reader or the network.
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pytest", "-q", *args, *selection],
        cwd=PROBE,
        env=environment,
        capture_output=True,
        text=True,
        timeout=90,
    )


def test_the_configured_deadline_stops_a_hang_instead_of_waiting_for_it() -> None:
    """The deadline: the run ends with a `Timeout` section naming the node, so a hung
    suite cannot outlast its own CI job.

    `1` is a probe value; the shipped deadline is pinned by the last test here.
    """
    result = _run(
        "import time\n\ndef test_sleeps_past_the_deadline():\n    time.sleep(30)\n",
        "-o",
        "timeout=1",
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "Timeout" in output, output
    assert "test_sleeps_past_the_deadline" in output, output


def test_the_deadline_does_not_budget_the_fixtures() -> None:
    """A slow fixture is work, not a hang: `timeout_func_only` keeps the deadline on
    the test body.

    Measured on this tree: `backend/tests/test_curated_variety.py` spent 300.63 s in
    setup composing the corpus. A deadline that counted setup would turn that honest
    five minutes red — the failure mode the `slow` marker exists to prevent
    elsewhere — so the deadline is body-only, and the root conftest's SIGALRM alarm
    stays the owner of a stuck setup, which it names.
    """
    result = _run(
        "import time\n\nimport pytest\n\n"
        "@pytest.fixture\ndef slow_fixture():\n    time.sleep(3.0)\n\n\n"
        "def test_the_body_is_instant(slow_fixture):\n    assert True\n",
        "-o",
        "timeout=1",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_slow_marked_test_outlives_the_configured_deadline() -> None:
    """The `slow` allowance covers pytest-timeout too, not only the root SIGALRM alarm."""
    result = _run(
        "import time\n\nimport pytest\n\n"
        "@pytest.mark.slow\ndef test_marked_sleeps_past_the_deadline():\n    time.sleep(2.2)\n",
        "-o",
        "timeout=1",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_an_unmarked_test_is_stopped_at_the_configured_deadline() -> None:
    """The slow marker is the allowance: an unmarked sleeper still hits the 300 s default."""
    result = _run(
        "import time\n\ndef test_unmarked_sleeps_past_the_deadline():\n    time.sleep(2.2)\n",
        "-o",
        "timeout=1",
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "test_unmarked_sleeps_past_the_deadline" in output, output
    assert "Timeout" in output, output


def test_two_workers_with_loadfile_keep_the_slow_allowance() -> None:
    """`-n 2 --dist loadfile` must not lose the slow marker on a worker."""
    result = _run(
        "import time\n\nimport pytest\n\n"
        "@pytest.mark.slow\ndef test_marked_sleeps_past_the_deadline():\n"
        "    time.sleep(2.2)\n",
        "-n",
        "2",
        "--dist",
        "loadfile",
        "-o",
        "timeout=1",
        extra={"test_fast.py": "def test_fast():\n    assert True\n"},
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_slow_deadline_is_fifteen_minutes() -> None:
    """900 s is 1.59x the worst measured 566.19 s slow corpus test, inside the 1200 s owner cap."""
    spec = importlib.util.spec_from_file_location(
        "root_conftest_timeout_policy", ROOT / "conftest.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.DEFAULT_TIMEOUT_S == 300.0
    assert module.SLOW_TIMEOUT_S == 900.0


def test_the_shipped_deadline_is_a_hang_guard_of_five_minutes(pytestconfig) -> None:
    """The default every run inherits: 300 s on the body, via a timer thread.

    Pinned because the number is a hang guard, not a budget. It began at 120 s and was
    raised to 300 the same night, on a measurement: the same corpus node took 26 s at
    load 9 and 63 s at load 11-12, so a 120 s cap turns a busy machine into false reds,
    and the older 300 s SIGALRM guard already did exactly that to two passing tests.
    Lowering it to "make the suite faster" still fails honest work; raising it needs a
    measurement like this one, not a feeling.
    """
    assert pytestconfig.getini("timeout") == "300"
    assert pytestconfig.getini("timeout_method") == "thread"
    assert pytestconfig.getini("timeout_func_only") is True


def test_the_session_line_names_the_cli_deadline_and_slow_allowance() -> None:
    """The session line reports the CLI deadline; a slow marker still wins over it."""
    result = _run(
        "import time\n\nimport pytest\n\n"
        "@pytest.mark.slow\ndef test_marked_sleeps():\n    time.sleep(1.2)\n\n\n"
        "def test_fast():\n    assert True\n",
        "--timeout=1",
        env={"PYTEST_TIMEOUT": "7"},
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "900 s for slow items, 1 s otherwise" in output, output


def test_the_session_line_names_the_ini_override_deadline() -> None:
    """`-o timeout=1` is the ini deadline the line reports."""
    result = _run("def test_ok():\n    assert True\n", "-o", "timeout=1")
    output = result.stdout + result.stderr
    assert "900 s for slow items, 1 s otherwise" in output, output


def test_the_session_line_names_the_default_ini_deadline() -> None:
    """With no CLI or env override the line reports the shipped 300 s ini deadline."""
    result = _run("def test_ok():\n    assert True\n")
    output = result.stdout + result.stderr
    assert "900 s for slow items, 300 s otherwise" in output, output


def test_the_session_line_names_the_env_deadline() -> None:
    """`PYTEST_TIMEOUT` is the effective deadline when no CLI option overrides it."""
    result = _run("def test_ok():\n    assert True\n", env={"PYTEST_TIMEOUT": "7"})
    output = result.stdout + result.stderr
    assert "900 s for slow items, 7 s otherwise" in output, output


def test_the_session_line_names_a_disabled_cli_deadline() -> None:
    """`--timeout=0` disables the non-slow deadline; the slow marker keeps its 900 s."""
    result = _run(
        "import time\n\nimport pytest\n\n"
        "@pytest.mark.slow\ndef test_marked_sleeps():\n    time.sleep(1.2)\n",
        "--timeout=0",
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "900 s for slow items, disabled otherwise" in output, output
