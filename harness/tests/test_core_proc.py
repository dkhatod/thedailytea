"""The one process runner's contracts (`harness/core/proc.py`).

Three exit contracts are pinned here, because they are what a caller compares against and what a
rewrite is most likely to "simplify" into an exception:

- the child's own code passes through, signals included (negative, never remapped);
- *our* timeout is the named sentinel `proc.TIMEOUT`, returned and not raised, so a tool that
  treats a hang as evidence keeps working;
- no *start* is an exception either: a tool this host cannot run (absent, or present and not
  executable) and a `cwd` that is not a directory come back as `Ran`, because LAW-QUEUE 47's
  "a missing tool is not a crash" is about the tool being unusable, not about one errno.

Every fixture is this interpreter with a one-line program: no network, no repository, no shell.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name: str):
    """Load harness/core/<name>.py by path.

    `harness/bin/harness.py` shadows the `harness` package as soon as any test puts
    `harness/bin` on sys.path -- `import harness` then finds that file, not the package
    (13 Dec: a full `pytest harness/tests` could not import `harness.core`). Loading by
    path keeps the primitive testable without depending on sys.path order. The structural
    fix is to move `tools.test_visibility` out of `bin/` so `bin/` never needs the path.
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


def test_input_reaches_the_childs_stdin_and_its_answer_is_text() -> None:
    """`git cat-file --batch` is a protocol on stdin; a caller with bytes to write needs `input`.

    Without it the child reads EOF at once and answers nothing, which is the falsifier: drop the
    argument and stdout is `\n`, not `dlrow\n`.
    """
    ran = proc.run(
        [sys.executable, "-c", "import sys; print(sys.stdin.read()[::-1])"],
        input="world",
    )

    assert (ran.code, ran.stdout) == (0, "dlrow\n")


def test_a_binary_run_keeps_bytes_and_refuses_to_join_them_as_text() -> None:
    """A blob is not UTF-8; decoding it would lose the bytes a caller indexes into."""
    ran = proc.run(
        [sys.executable, "-c", "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"],
        input=b"\xff\x00raw",
        text=False,
    )

    assert (ran.code, ran.stdout) == (0, b"\xff\x00raw")
    assert isinstance(ran.stderr, bytes)
    with pytest.raises(TypeError):
        _ = ran.output


def test_a_binary_timeout_keeps_its_mode_instead_of_handing_back_empty_text() -> None:
    """The sentinel branch must not answer a bytes caller with `""`.

    A caller indexing `ran.stdout` for `b"\\n"` would fail on the *timeout* path, which is the
    one path a reader never exercises by hand.
    """
    ran = proc.run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5, text=False)

    assert (ran.code, ran.stdout, ran.stderr) == (proc.TIMEOUT, b"", b"")


def test_a_text_run_offers_its_stdout_as_text_without_a_cast() -> None:
    """The narrowed read a caller uses instead of `str(ran.stdout)`."""
    ran = proc.run([sys.executable, "-c", "print('hi')"])

    assert ran.text is True
    assert ran.text_out == "hi\n"


def test_a_binary_run_has_no_text_view_rather_than_the_repr_of_its_bytes() -> None:
    """`str(ran.stdout)` on a bytes run is the string `b'\\xff'`: it prints like an answer.

    That string is the workaround three callers paid while `stdout: str | bytes` could not be
    narrowed by `text=True`. The mode is on the value now, so a text helper reading a bytes run
    gets `None` -- and the repr is kept here as the falsifier, not as an answer.
    """
    ran = proc.run(
        [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\xff')"], text=False
    )

    assert ran.text is False
    assert ran.text_out is None
    assert str(ran.stdout) == "b'\\xff'"


def test_a_missing_tool_keeps_its_binary_callers_mode_in_both_streams() -> None:
    """The absence path handed a `text=False` caller `b""` on stdout and a `str` on stderr.

    One value in two modes: the branch a reader never exercises by hand (it needs a host without
    the tool) stood outside the module's own `one mode, chosen once` contract.
    """
    ran = proc.run(["no-such-tool-raw-debt"], text=False)

    assert ran.code == proc.MISSING
    assert ran.stdout == b""
    assert ran.stderr == b"no such tool: no-such-tool-raw-debt\n"


def test_a_binary_log_file_is_written_without_a_decoder(tmp_path: Path) -> None:
    """`to_log` together with `text=False` keeps the file's bytes and the mode's empty streams.

    Measured: subprocess writes the handle's file descriptor directly, so opening the log `w` or
    `wb` changes nothing observable here -- what a caller can be wrong about is the *returned*
    `Ran`, which must carry `b""` rather than the `None` a logged run leaves in `stdout`.
    """
    log = tmp_path / "bin.log"

    ran = proc.run(
        [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\xff\\n')"],
        to_log=log,
        text=False,
    )

    assert (ran.code, ran.stdout, ran.stderr) == (0, b"", b"")
    assert log.read_bytes() == b"\xff\n"


def test_a_tool_present_but_not_executable_is_a_ran_and_not_an_exception(
    tmp_path: Path,
) -> None:
    """`except FileNotFoundError` forgave the one failure the author thought of.

    `PermissionError` is the same fact to a caller -- we never ran anything, so there is no
    answer -- and it used to leave `proc.run` as a traceback (review raw-runner §2).
    """
    tool = tmp_path / "noexec-tool"
    tool.write_text("#!/bin/sh\nprint('never')\n")
    tool.chmod(0o644)

    ran = proc.run([str(tool)])

    assert (ran.code, ran.stdout) == (proc.UNAVAILABLE, "")
    assert ran.unavailable is True
    assert ran.missing is False, "it is on this host; it would not run"
    assert "noexec-tool" in ran.stderr, ran.stderr


def test_a_cwd_that_is_a_file_is_a_ran_and_not_an_exception(tmp_path: Path) -> None:
    """The second uncaught `OSError`: a lane's `root` replaced by a file (`_tip` passes `cwd`)."""
    afile = tmp_path / "afile"
    afile.write_text("")

    ran = proc.run([sys.executable, "-c", "print('never')"], cwd=afile)

    assert (ran.code, ran.stdout) == (proc.UNAVAILABLE, "")
    assert ran.unavailable is True
    assert str(afile) in ran.stderr, ran.stderr
