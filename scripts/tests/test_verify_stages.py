"""The gate's stages are attributed, not aborted: a red static stage must not hide the suite.

The incident these tests exist for: `make verify-fast` was one recipe behind three prerequisites, so
a pre-existing `ruff format` red in a file the lane never touched ended the run before the fast
suite. `make verdict` reads that suite's recorded run from the lake, so every verdict at the sha
said `UNKNOWN: no run in the lake` -- the merge gate could not be fed at all.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import verify_stages  # noqa: E402  # pyrefly: ignore[missing-import]


class Fake:
    """A `subprocess.run` that records the commands and answers with a scripted code."""

    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.commands: list[str] = []

    def __call__(self, command, **kwargs):
        self.commands.append(command)

        class Answered:
            returncode = self.codes.pop(0)

        return Answered()


def test_a_red_stage_does_not_stop_the_next_one(capsys) -> None:
    """The whole point: the suite runs even when the static stage is red, and both are reported."""
    fake = Fake(1, 0)
    code = verify_stages.main(["static=ruff check .", "suite=pytest -q"], run=fake)
    assert code == 1
    assert fake.commands == ["ruff check .", "pytest -q"]
    printed = capsys.readouterr().out
    assert "stage static: exit 1" in printed
    assert "stage suite: exit 0" in printed


def test_the_exit_is_the_worst_gated_stage_not_the_last_one() -> None:
    """A later green must not overwrite an earlier red: the worst code wins, whatever the order."""
    assert verify_stages.main(["a=false", "b=exit 2", "c=true"], run=Fake(1, 2, 0)) == 2
    assert verify_stages.main(["a=false", "b=true"], run=Fake(1, 0)) == 1
    assert verify_stages.main(["a=true", "b=exit 2"], run=Fake(0, 2)) == 2


def test_an_advisory_stage_is_reported_and_does_not_set_the_exit(capsys) -> None:
    """A warm-up measures nothing about the tree: its failure is printed, and the exit stays 0."""
    code = verify_stages.main(
        ["--advisory", "warm=make warm-compose", "suite=true"], run=Fake(1, 0)
    )
    assert code == 0
    printed = capsys.readouterr().out
    assert "stage warm: exit 1 (advisory)" in printed
    assert "advisory" in printed.splitlines()[-1]


def test_a_stage_killed_by_a_signal_is_red_not_green(capsys) -> None:
    """The machine kills stages: memguard's timeout, the OOM killer. -9 is not "the best so far".

    A `max()` over exit codes would read -9 as 0 and print a green gate over a stage that never
    finished -- the vacuous green this repository keeps paying for.
    """
    assert verify_stages.main(["slow=build", "suite=true"], run=Fake(-9, 0)) == 137
    printed = capsys.readouterr().out
    assert "slow: exit 137" in printed
    assert "1 of 2 gated stage(s) red: slow (exit 137)" in printed


def test_a_red_suite_is_never_swallowed(capsys) -> None:
    """`make verify-fast` must still fail when the suite is the stage that went red."""
    assert verify_stages.main(["suite=pytest -q"], run=Fake(1)) == 1
    assert "stage suite: exit 1" in capsys.readouterr().out


def test_naming_no_gated_stage_is_usage_not_a_green(capsys) -> None:
    """Green must require something measured: a run that measured nothing exits 3."""
    fake = Fake()
    assert verify_stages.main(["--advisory", "warm=warm"], run=fake) == verify_stages.USAGE
    assert fake.commands == []
    assert "nothing would be measured" in capsys.readouterr().err


def test_a_stage_without_a_command_is_usage() -> None:
    """`label=` is a typo that would silently skip a stage; it is refused before anything runs."""
    fake = Fake()
    assert verify_stages.main(["suite="], run=fake) == verify_stages.USAGE
    assert fake.commands == []


def test_stage_env_drops_make_level_so_a_stage_runs_make_as_a_door(monkeypatch) -> None:
    """GNU make 4.3 prints `make[1]: Entering directory` for a child it thinks is a sub-make.

    A stage that spawns `make` inherited the outer recipe's `MAKELEVEL`, so on the Linux runner the
    banner entered a page whose lines are pinned. macOS make 3.81 does not auto-enable it; the
    env vars are set here because the reader is the variable, not the make version. `stage_env`
    then sets `MAKEFLAGS=--no-print-directory` (the sibling contract), so the pop is pinned on
    `MAKELEVEL` and `MFLAGS` and the flag itself is pinned by
    `test_stage_env_turns_off_the_make_directory_banner_and_drops_jobserver_flags`.
    """
    monkeypatch.setenv("MAKELEVEL", "1")
    monkeypatch.setenv("MAKEFLAGS", "w")
    monkeypatch.setenv("MFLAGS", "-w")
    monkeypatch.setenv("KEEP_ME", "yes")
    env = verify_stages.stage_env()
    assert "MAKELEVEL" not in env and "MFLAGS" not in env
    assert env["MAKEFLAGS"] == "--no-print-directory", env["MAKEFLAGS"]
    assert env["KEEP_ME"] == "yes"


def test_the_real_wiring_runs_a_shell_command_and_reports_its_code(capsys) -> None:
    """The fake never touches `subprocess`: one real pass proves the shell wiring and the stream."""
    assert verify_stages.main(["static=false", "suite=echo reachable"]) == 1
    printed = capsys.readouterr().out
    assert "reachable" in printed
    assert "stage suite: exit 0" in printed


def _recipe(target: str) -> list[str]:
    """The Makefile's recipe lines for one target, continuation-aware and tab-stripped.

    A target-specific variable (`verify-fast: KIT_CAP := 6144`) matches `^target:` and carries no
    recipe: the rule line is the one with no `=` on it, and the assignment above it is what made
    this helper return `[]` and its gate red for a day.
    """
    lines = (REPO / "Makefile").read_text().splitlines()
    start = next(
        i
        for i, line in enumerate(lines)
        if re.match(rf"^{re.escape(target)}\s*:", line) and "=" not in line
    )
    body: list[str] = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        body.append(line.strip().removesuffix("\\").strip())
    return [line for line in body if line]


def test_the_gate_attributes_its_stages_and_keeps_the_lake_label() -> None:
    """The revert guard: back to prerequisites and the suite is skipped again when lint is red.

    `observe run verify-fast` is also pinned here -- the label is what `make verdict` reads as the
    fast gate's run, so renaming it silently empties the verdict's suite clause.
    """
    recipe = " ".join(_recipe("verify-fast"))
    assert "scripts/verify_stages.py" in recipe
    for stage in ("static=", "suite="):
        assert stage in recipe, f"`make verify-fast` no longer names its {stage} stage"
    assert "observe run verify-fast" in recipe, "the observer's label is what verdict reads"
    # A target-specific assignment (`verify-fast: KIT_CAP := 6144`) is not a prerequisite: it is
    # the cap this recipe alone raises, and reading it as one refuses the pin that makes it real.
    assert not re.search(
        r"^verify-fast:[ \t]+(?![A-Za-z_][\w-]*\s*[?:+]?=)\S",
        (REPO / "Makefile").read_text(),
        re.MULTILINE,
    ), (
        "verify-fast has prerequisites again: make stops the recipe when one fails, so the suite "
        "is skipped exactly when a static stage is red"
    )


def test_stage_env_turns_off_the_make_directory_banner_and_drops_jobserver_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GNU Make 4.3 prints `Entering directory` for any sub-make under MAKELEVEL > 0.

    `stage_env` pops MAKEFLAGS/MFLAGS so a nested make does not warn about missing jobserver
    descriptors, but `--no-print-directory` is not a jobserver flag: dropping it (or never
    setting it) turned the suite's `make help` (test_first_minute's line cap) and `make selftest`
    (test_ops_verdicts' empty-output assertion) red under `make verify-fast` on GNU Make 4.3.
    """
    monkeypatch.setenv("MAKEFLAGS", "w --jobserver-auth=3,4 ARGS=--lane\\ x")
    monkeypatch.setenv("MFLAGS", "-w")
    env = verify_stages.stage_env()
    flags = env.get("MAKEFLAGS")
    assert flags == "--no-print-directory", flags
    assert "MFLAGS" not in env, "MFLAGS"
    assert "jobserver" not in flags, flags


@pytest.mark.parametrize("spec", ["noequals", "=orphan", "lonely="])
def test_a_malformed_spec_is_refused(spec: str) -> None:
    with pytest.raises(ValueError, match="LABEL=COMMAND"):
        verify_stages.parse(spec)
