"""Run the stages of a gate so one red stage cannot hide the rest of them.

`make verify-fast` used to be a recipe behind three prerequisites, so the first red ended the run.
A pre-existing `ruff format` failure in a file the lane never touched meant the fast suite never
ran -- and `make verdict` reads that suite's run from the lake, so every verdict at that sha said
`UNKNOWN: no run in the lake`. A gate that cannot be fed is not a gate.

The rule, in one sentence: **every stage runs, each prints its own exit, and the process exits with
the worst exit any gated stage returned**.

    uv run python scripts/verify_stages.py \\
        --advisory "warm-compose=make --no-print-directory warm-compose" \\
        --stage "suite=uv run pytest -q" --stage "lint=uv run ruff check ."

An **advisory** stage is a warm-up or an offline asset proof: it is reported, and its failure does
not set the exit, because it measures nothing about the tree. The Makefile owns which stages run;
this file owns nothing about them, which is why the next caller (a lane's own subset, the slow half
of `verify-full`) reuses it as one more command line instead of a second stage runner.

Exits: **0** every gated stage passed · **1/2** the worst gated stage's own code · **3** usage -- no
gated stage named, a stage with no command, or a shell that is not there. Never 0 having measured
nothing.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from typing import Protocol

USAGE = 3

#: What a stage is: its label in the report, and the shell command `make` would have run.
Stage = tuple[str, str]


class Finished(Protocol):
    """What a finished stage answers: its exit code, which is the whole of what is attributed."""

    returncode: int


Runner = Callable[..., Finished]


def parse(spec: str) -> Stage:
    """`LABEL=COMMAND` -> (label, command); split on the first `=`, so commands may contain one."""
    label, separator, command = spec.partition("=")
    if not separator or not label.strip() or not command.strip():
        raise ValueError(f"expected LABEL=COMMAND, got {spec!r}")
    return label.strip(), command.strip()


def stage_env() -> dict[str, str]:
    """The environment without make's jobserver flags or its sub-make depth, banner turned off.

    A nested make that inherits `MAKEFLAGS` but not the jobserver's descriptors warns and falls back
    to `-j1`; the stages are sequential anyway, so the flags buy nothing and the warning is noise.
    `MAKELEVEL` goes too: GNU make 4.3 prints `make[1]: Entering directory ...` for any make it
    believes is a sub-make, so a stage that spawns `make` inherited a banner no pinned page counted.
    `--no-print-directory` is not a jobserver flag: GNU Make 4.3 turns the directory banner on for
    every sub-make under `MAKELEVEL > 0`, so popping MAKEFLAGS without this made each `make` the
    suite's tests spawn (`make help` in test_first_minute, `make selftest` in test_ops_verdicts)
    print `Entering directory` and red the stage.
    """
    env = dict(os.environ)
    for key in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL"):
        env.pop(key, None)
    env["MAKEFLAGS"] = "--no-print-directory"
    return env


def run_stage(label: str, command: str, *, advisory: bool, run: Runner) -> int:
    """Run one stage here, streaming its output, and return its own exit code."""
    print(f"stage {label}: {command}", flush=True)
    # A stage *is* a shell command: that is the data the Makefile hands over, and quoting it into
    # an argv list here would be a second, worse parser of the same line.
    code = int(run(command, shell=True, env=stage_env()).returncode)  # noqa: S604
    if code < 0:
        # Killed by a signal: memguard's timeout, the OOM killer, a closed pipe. A stage that never
        # finished is red, and `max()` over exit codes would read -9 as 0 and print a green gate.
        # 128 + signal is the shell's own convention for the same fact.
        code = 128 - code
    print(f"stage {label}: exit {code}{' (advisory)' if advisory else ''}", flush=True)
    return code


def _args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True, description=__doc__.splitlines()[0])
    parser.add_argument(
        "stages", nargs="*", metavar="LABEL=COMMAND", help="a stage whose exit gates"
    )
    parser.add_argument(
        "--stage",
        action="append",
        default=[],
        dest="more",
        metavar="LABEL=COMMAND",
        help="the same, one flag per stage (what the Makefile uses)",
    )
    parser.add_argument(
        "--advisory",
        action="append",
        default=[],
        metavar="LABEL=COMMAND",
        help="a stage whose exit is reported and does not gate (a warm-up, an asset proof)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, *, run: Runner = subprocess.run) -> int:
    """Run the advisory stages, then the gated ones, and return the worst gated exit."""
    args = _args(argv)
    try:
        advisory = [parse(spec) for spec in args.advisory]
        gated = [parse(spec) for spec in [*args.stages, *args.more]]
    except ValueError as exc:
        print(f"verify-stages: {exc}", file=sys.stderr)
        return USAGE
    if not gated:
        print(
            "verify-stages: no gated stage named, so nothing would be measured -- exit 3, never 0",
            file=sys.stderr,
        )
        return USAGE
    for label, command in advisory:
        run_stage(label, command, advisory=True, run=run)
    worst = 0
    red: list[str] = []
    for label, command in gated:
        code = run_stage(label, command, advisory=False, run=run)
        worst = max(worst, code)
        if code:
            red.append(f"{label} (exit {code})")
    gated_count = len(gated)
    note = f"; {len(advisory)} advisory stage(s) above" if advisory else ""
    if worst:
        print(f"verify-stages: {len(red)} of {gated_count} gated stage(s) red: {', '.join(red)}")
        print(f"verify-stages: exit {worst} -- the worst gated stage's code{note}")
    else:
        print(f"verify-stages: {gated_count} gated stage(s) green, exit 0{note}")
    return worst


if __name__ == "__main__":
    sys.exit(main())
