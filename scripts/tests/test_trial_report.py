"""`make trial-report`: the rates the blind trial pre-registered, and the ways they can lie.

`ADOPTION-TRIAL.md` names what would make the trial worthless — counting invocations per bash call
instead of per session, reporting `0 of N adopting` when it is `0 of 0 measured`, and scoring an arm
from an invented denominator. Each of those is a test here, on a lake built by hand, so the
instrument's arithmetic is checked against a known answer instead of tonight's file:

- **per session, not per invocation** — ten runs of the same scoped tool in one session is one
  discovery, and a lane that comes back after an hour is a second session;
- **`discover` and `bypass` are two labels** — one row invokes a tool, another carries
  `bypass: true`, and the report reads each from its own field rather than from the command's shape;
- **an empty arm is not a zero** — a lake with no row prints `0 of 0 measured` and exits 2, and so
  does a lake that is not there; the two say different sentences because they are different facts;
- **the blind arm is derived from the tree** — a brief that names no tool is blind, a brief that
  names one is routed, and a missing brief is routed: the denominator is re-derivable by a stranger.

The template's own check lives here too, and only where the template exists: `harness-local/` is not
versioned, so a fresh clone skips it rather than passing it. `git grep` cannot see the template at
all — it is ignored, so `git grep -n 'make ' BLIND-TEMPLATE.md` is a false pass — and that is why
the assertion reads the file.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import trial_report  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

BRIEFS = Path(__file__).resolve().parents[2] / "harness-local" / "briefs"


def row(
    ts: str,
    cmd: str = "make search TERM=card",
    *,
    branch: str = "lane/probe",
    seconds: int = 10,
    exit: int = 0,
    **extra: object,
) -> str:
    return json.dumps(
        {"ts": ts, "seconds": seconds, "exit": exit, "cmd": cmd, "branch": branch, **extra}
    )


def lake(tmp_path: Path, rows: list[str]) -> Path:
    path = tmp_path / "receipts.jsonl"
    path.write_text("\n".join(rows) + ("\n" if rows else ""), encoding="utf-8")
    return path


def session_of(
    rows: list[str], gap: int = trial_report.SESSION_GAP_S
) -> list[trial_report.Session]:
    receipts = [trial_report.Receipt(**item) for item in map(_as_receipt, rows)]
    return trial_report.sessions(receipts, gap)


def _as_receipt(line: str) -> dict[str, object]:
    got = json.loads(line)
    return {
        "ts": trial_report._stamp(got["ts"]),
        "seconds": got["seconds"],
        "exit": got["exit"],
        "cmd": got["cmd"],
        "bypass": got.get("bypass") is True,
        "capacity": got.get("capacity"),
        "branch": got["branch"],
        # The same two readings `read_rows` does, so a hand-built lake joins the way the file does.
        "lane": trial_report.lane_of(got),
        "wait_s": trial_report._float(got.get("wait_s")),
    }


def test_one_session_ten_invocations_is_one_discovery(tmp_path: Path) -> None:
    rows = [row(f"2026-12-15T10:{minute:02d}:00Z", "make search TERM=card") for minute in range(10)]
    made = session_of(rows)
    assert len(made) == 1
    assert made[0].tool == "search"
    assert len(made[0].rows) == 10


def test_a_long_silence_splits_a_lane_into_two_sessions() -> None:
    rows = [
        row("2026-12-15T10:00:00Z", "make search TERM=a"),
        row("2026-12-15T10:05:00Z", "make search TERM=b"),
        row("2026-12-15T13:00:00Z", "uv run pytest harness/tests -q", exit=1),
    ]
    made = session_of(rows)
    assert [len(session.rows) for session in made] == [2, 1]
    assert made[0].tool == "search"
    assert made[1].tool is None  # the second session never found the toolbelt
    assert made[1].first_legal is None  # its one command exited 1


def test_the_first_legal_command_is_the_first_one_that_ran_clean() -> None:
    rows = [
        row("2026-12-15T10:00:00Z", "make no-such-target", exit=2),
        row("2026-12-15T10:00:30Z", "make search TERM=card", exit=0),
    ]
    session = session_of(rows)[0]
    assert session.first.cmd == "make no-such-target"
    assert session.first_legal is not None
    assert session.first_legal.cmd == "make search TERM=card"


def test_ttc_is_measured_from_the_sessions_first_guarded_command() -> None:
    rows = [
        row("2026-12-15T10:00:00Z", "uv run pytest harness/tests -q", seconds=60),
        row("2026-12-15T10:02:00Z", "make explain ARGS=--list"),
    ]
    assert session_of(rows)[0].ttc_s == 120


def test_a_bypass_row_is_read_from_its_own_field() -> None:
    rows = [
        row(
            "2026-12-15T10:00:00Z",
            "make verify-static-changed BASE=HEAD",
            bypass=True,
            capacity="bypass",
        ),
        row("2026-12-15T10:02:00Z", "make explain", bypass=False, capacity="held"),
    ]
    session = session_of(rows)[0]
    assert session.bypasses == 1
    assert [item.capacity for item in session.rows] == ["bypass", "held"]


def test_an_empty_lake_is_zero_of_zero_measured_and_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = lake(tmp_path, [])
    code = trial_report.main(["--path", str(path), "--briefs", str(tmp_path / "briefs")])
    assert code == 2
    assert "0 of 0 measured" in capsys.readouterr().err


def test_a_missing_lake_refuses_by_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = trial_report.main(["--path", str(tmp_path / "absent.jsonl")])
    assert code == 2
    assert trial_report.REFUSAL in capsys.readouterr().err


def test_a_selection_that_matches_nothing_is_zero_of_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = lake(tmp_path, [row("2026-12-15T10:00:00Z")])
    code = trial_report.main(["--path", str(path), "--lanes", "someone-else"])
    assert code == 2
    assert "0 of 0 measured" in capsys.readouterr().err


def test_the_arm_classifies_a_blind_brief_from_the_tree(tmp_path: Path) -> None:
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "blind-lane.md").write_text("# Brief — find out what breaks\n\nNo tool named.\n")
    (briefs / "routed-lane.md").write_text("# Brief — run `make verify-fast`\n")
    rows = [
        row("2026-12-15T10:00:00Z", "make search", branch="lane/blind-lane"),
        row("2026-12-15T10:05:00Z", "make verify-fast", branch="lane/routed-lane"),
    ]
    made = session_of(rows)
    assert trial_report.blind("lane/blind-lane", briefs)[0] is True
    assert trial_report.blind("lane/routed-lane", briefs)[0] is False
    assert trial_report.blind("lane/no-brief", briefs)[0] is False
    lines = "\n".join(trial_report.arm_lines(made, briefs))
    assert "1 of 1 measured" in lines  # a running count, not the pre-registered 12


def test_an_empty_blind_arm_says_measured_not_of_twelve(tmp_path: Path) -> None:
    made = session_of([row("2026-12-15T10:00:00Z", "make verify-fast")])
    lines = "\n".join(trial_report.arm_lines(made, tmp_path / "briefs"))
    assert "0 of 0 measured" in lines
    assert "0 of 12" not in lines


def test_c3_names_the_class_it_cannot_measure(tmp_path: Path) -> None:
    rows = [
        row("2026-12-15T10:00:00Z", "make verify-fast", seconds=600, capacity="held"),
        row("2026-12-15T11:00:00Z", "make verify-fast", seconds=600, capacity="held"),
    ]
    made = session_of(rows)
    wall, b1 = sum(s.wall_s for s in made), sum(s.b1_s for s in made)
    line = trial_report._claim_c3(made, wall, b1, "1%")
    assert "unattributable" in line
    assert "wait_s" in line  # the field, and the rows recorded before it: a floor, not a zero


def test_c3_scores_the_queue_once_a_row_carries_wait_s(tmp_path: Path) -> None:
    """The second field the trial named: a row's queue seconds make B6 measurable against B1."""
    rows = [
        row("2026-12-15T10:00:00Z", "make verify-fast", seconds=600, capacity="held", wait_s=40.5),
        row("2026-12-15T10:10:00Z", "make verify-fast", seconds=600, capacity="held", wait_s=0.0),
    ]
    made = session_of(rows)
    wall, b1 = sum(s.wall_s for s in made), sum(s.b1_s for s in made)
    line = trial_report._claim_c3(made, wall, b1, "84%")
    assert "40.5 s" in line, line
    assert "B6" in line and "2 of 2" in line, line


def test_a_row_is_selected_by_the_lane_the_guard_wrote_not_only_its_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`blind-01` did real work and `LANES=blind-01` found `0 of 0`: selection read the branch only.

    The guard now writes the lane it derived, so the id a trial names is the row's own field, and a
    lane whose branch was renamed or checked out detached stays findable by the id it worked under.
    """
    path = lake(
        tmp_path,
        [row("2026-12-15T10:00:00Z", branch="lane/renamed-at-noon", lane="blind-01")],
    )
    code = trial_report.main(
        ["--path", str(path), "--lanes", "blind-01", "--json", "--briefs", str(tmp_path)]
    )
    assert code == 0, capsys.readouterr()
    got = json.loads(capsys.readouterr().out)
    assert [session["lane"] for session in got["sessions"]] == ["blind-01"]


def test_a_detached_row_is_found_by_its_commit_prefix(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A detached head writes `detached:<short-sha>`; the trial must be able to name that lane."""
    path = lake(tmp_path, [row("2026-12-15T10:00:00Z", branch="HEAD", lane="detached:abc1234")])
    code = trial_report.main(["--path", str(path), "--lanes", "detached:abc1"])
    assert code == 0, capsys.readouterr()
    assert "detached:abc1234" in capsys.readouterr().out


def test_the_json_answer_carries_the_same_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = lake(tmp_path, [row("2026-12-15T10:00:00Z"), row("2026-12-15T10:01:00Z")])
    assert (
        trial_report.main(["--path", str(path), "--json", "--briefs", str(tmp_path / "briefs")])
        == 0
    )
    got = json.loads(capsys.readouterr().out)
    assert got["totals"] == {
        "sessions": 1,
        "discovered": 1,
        "blind_sessions": 0,
        "wall_s": 70,
        "b1_s": 20,
        "queue_s": 0.0,
    }


def _harness_targets(makefile: Path) -> set[str]:
    """Makefile targets whose recipe runs code under `scripts/`, `harness/` or `tools/`."""
    targets: set[str] = set()
    current: str | None = None
    recipe: list[str] = []

    def close() -> None:
        nonlocal current, recipe
        if current is not None:
            text = " ".join(recipe)
            if re.search(r"(?:scripts|harness|tools)/[\w./-]+|python -m harness", text):
                targets.add(current)
        current, recipe = None, []

    for line in makefile.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z0-9_.-]+):(?!=)", line)
        if match:
            close()
            if not match.group(1).startswith("."):
                current = match.group(1)
                recipe = [line[match.end() :]]
        elif current is not None and line.startswith("\t"):
            recipe.append(line)
        elif current is not None and (line.startswith("#") or not line.strip()):
            continue
        elif current is not None:
            close()
    close()
    return targets


def _tool_targets() -> set[str]:
    covered: set[str] = set()
    for _name, prefixes in trial_report.TOOLS:
        for prefix in prefixes:
            match = re.match(r"make\s+([a-z0-9-]+)$", prefix)
            if match:
                covered.add(match.group(1))
    return covered


def test_every_harness_target_is_a_tool_or_declared_not_a_tool() -> None:
    """A new harness verb cannot silently fall out of the discovery list (same lesson as
    parameters)."""
    targets = _harness_targets(SCRIPTS.parent / "Makefile")
    assert {
        "tip-audit",
        "selftest",
        "search",
        "brief-check",
        "reachable",
        "mttc",
        "visibility-ingest",
        "visibility-report",
    } <= targets
    tools = _tool_targets()
    uncovered = sorted(
        target
        for target in targets
        if target not in tools and target not in trial_report.NOT_A_TOOL
    )
    assert not uncovered, f"harness targets in neither TOOLS nor NOT_A_TOOL: {uncovered}"
    stale = sorted(trial_report.NOT_A_TOOL - targets)
    assert not stale, f"NOT_A_TOOL names targets that no longer run harness code: {stale}"


def test_the_missing_harness_verbs_are_scoped_tools() -> None:
    prefixes = {prefix for _name, rows in trial_report.TOOLS for prefix in rows}
    for verb in ("tip-audit", "reds", "selftest", "search", "brief-check", "reachable"):
        assert f"make {verb}" in prefixes


def test_briefs_default_is_the_product_neutral_local_root() -> None:
    assert trial_report.BRIEFS == BRIEFS


def test_the_blind_template_names_no_tool() -> None:
    page = BRIEFS / "BLIND-TEMPLATE.md"
    if not page.is_file():
        pytest.skip("harness-local/ is not versioned: a fresh clone has no template to check")
    text = page.read_text(encoding="utf-8")
    named = [word for word in trial_report.TOOL_WORDS if word in text]
    assert not named, f"the blind template names a tool ({named}), so the arm measures obedience"
    assert "first" in text.lower()  # the line asking the lane what it chose first


def test_the_script_imports_when_selftest_hands_it_pythonpath_on_the_root() -> None:
    """`make selftest` runs every row with `PYTHONPATH=<root>`; the script must still import.

    `harness/bin/harness.py` is a *module* named `harness`; with `harness/bin` on the path ahead
    of a root that was already in `sys.path`, `from harness.bin...` failed with "'harness' is not a
    package" (nightly 49819398551, 16 Dec). A fresh process is the only way to see it: an import
    test inside pytest has this test module's own path entries.
    """
    root = SCRIPTS.parent.resolve()
    run = proc.run(
        (sys.executable, str(SCRIPTS / "trial_report.py"), "--help"),
        cwd=root,
        env={**os.environ, "PYTHONPATH": str(root)},
        timeout=20,
    )
    assert run.code == 0, run.stderr
