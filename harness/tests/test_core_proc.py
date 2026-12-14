"""The one process runner's contracts (`harness/core/proc.py`).

Two exit contracts are pinned here, because they are what a caller compares against and what a
rewrite is most likely to "simplify" into an exception:

- the child's own code passes through, signals included (negative, never remapped);
- *our* timeout is the named sentinel `proc.TIMEOUT`, returned and not raised, so a tool that
  treats a hang as evidence keeps working.

Every fixture is this interpreter with a one-line program: no network, no repository, no shell.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name: str):
    """Load harness/core/<name>.py by path.

    `harness/bin/harness.py` shadows the `harness` package as soon as any test puts
    `harness/bin` on sys.path -- `import harness` then finds that file, not the package
    (13 Dec: a full `pytest harness/tests` could not import `harness.core`). Loading by
    path keeps the primitive testable without depending on sys.path order. The structural
    fix is to move `tdt_test_visibility` out of `bin/` so `bin/` never needs the path.
    """
    import importlib.util as _ilu

    path = REPO / "harness" / "core" / f"{name}.py"
    spec = _ilu.spec_from_file_location(f"harness_core_{name}", path)
    # Two statements, not one `and`: pyrefly narrows on each assert, not across a conjunction.
    assert spec is not None, path
    assert spec.loader is not None, path
    module = _ilu.module_from_spec(spec)
    sys.modules.setdefault(f"harness_core_{name}", module)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(REPO))

proc = _load("proc")


def test_the_childs_own_exit_code_passes_through() -> None:
    ran = proc.run([sys.executable, "-c", "raise SystemExit(3)"])

    assert ran.code == 3
    assert ran.ok is False
    assert (ran.stdout, ran.stderr) == ("", "")


def test_a_signal_death_stays_negative_so_a_caller_can_tell_how_it_died() -> None:
    """`-9` and `137` are different facts: clamping the code would hide the signal."""
    ran = proc.run(
        [sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"]
    )

    assert ran.code == -9
    assert ran.ok is False


def test_our_own_timeout_is_the_sentinel_and_not_an_exception() -> None:
    ran = proc.run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5)

    assert ran.code == proc.TIMEOUT == 124
    assert ran.timed_out is True
    assert ran.ok is False


def test_a_child_that_ends_within_its_budget_is_never_the_sentinel() -> None:
    ran = proc.run([sys.executable, "-c", "print('done')"], timeout=30)

    assert (ran.code, ran.timed_out, ran.ok) == (0, False, True)
    assert ran.stdout == "done\n"


def test_cwd_env_and_both_streams_are_captured_separately(tmp_path: Path) -> None:
    ran = proc.run(
        [
            sys.executable,
            "-c",
            "import os, sys; print(os.getcwd()); print(os.environ['LANE_MARK'], file=sys.stderr)",
        ],
        cwd=tmp_path,
        env={**os.environ, "LANE_MARK": "here"},
    )

    assert Path(ran.stdout.strip()).resolve() == tmp_path.resolve()
    assert ran.stderr.strip() == "here"
    assert ran.argv[0] == sys.executable, "the argv is kept for the failure message"


def test_a_timeout_reports_no_output_rather_than_a_partial_line() -> None:
    """Partial capture is not guaranteed once a child is killed, so it is never offered."""
    ran = proc.run(
        [sys.executable, "-u", "-c", "print('half'); import time; time.sleep(30)"], timeout=1.0
    )

    assert ran.timed_out is True
    assert ran.stdout == ""
