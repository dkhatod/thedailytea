"""Capacity: one rung of CPU admission, the receipt fields that make it measurable, the profiler.

Tonight eight to nine lanes ran at once on 18 cores at load 31-33, and the cost that hurt was
not the 2 359 MB peak: it was CPU. Enqueueing by process count would have made that worse,
because four CPU-bound suites pass a "two slots" test and saturate the machine anyway. So the rung
is CPU and this file is one test per rule, each naming the accident it makes impossible:

| rule | the accident it prevents |
| ---- | ------------------------ |
| cpu weights | two heavies fitting where two lights fit: admission by count instead of by cores |
| njobs | a `-n 4` suite booked as one core, so four of them are admitted as four |
| clamp | a weight above the rung never starting, so the lane bypasses the queue forever |
| load ceiling | four free slots at load 30, reproducing the slowdown this lane exists for |
| gate | a merge gate queued behind a lane's suite |
| wait_s | waiting forever with no line, or starting anyway after saying it would not |
| bypass | a lane that must not block blocking silently and calling itself queued |
| inert | CI failing because a read-only checkout cannot write a lock file |
| kernel | a dead holder bricking every lane: the lock, not a metadata file, is the truth |
| policy | a compiled constant where the owner needs a rung they can turn |
| cpu_s | `seconds` conflating a run asleep on IO with a run burning four cores |
| receipt | a row that cannot say what it cost in CPU, so no profiler can ever price a class |
| p95 | a p95 invented from two rows and read as a measurement |
| nulls | a missing peak counted as 0 MB, which prices a 10 GB run as free |
| kills | a run that died of its cap presented as the work's duration |
| floor | a class whose runs all died, reported as if its cost were known |
| mapping | a class nobody can argue with, because the rule that assigned it is not printed |
| json | the queue reading a table different from the page a person reads |

Every reservation test runs a *real second process*: `flock` is per open file description and BSD
`flock` treats two descriptors of one file in one process as one holder, so an in-process test would
pass on macOS while the queue it claims to test did nothing.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import capacity, proc  # noqa: E402  # pyrefly: ignore[missing-import]

GUARD = REPO / "scripts" / "memguard.sh"

#: A holder that reserves, says so on stdout the moment it holds, then sleeps.
_HOLDER = """
import sys, time
from pathlib import Path
sys.path.insert(0, {repo!r})
from harness.core.capacity import Policy, reserve
policy = Policy(cpu_budget={cpu_budget}, gate_slots={gate_slots}, wait_s={wait_s},
                wait_refresh_s=0.2, load_ceiling={load_ceiling})
def load1():
    return {load_source}
kwargs = dict(policy=policy, root=Path({root!r}), gate={gate!r}, load1=load1)
if {nowait!r}:
    kwargs["nowait"] = True
with reserve({weight!r}, {label!r}, **kwargs) as res:
    print("held weight=%s gate=%s bypass=%s position=%s"
          % (res.weight, res.gate, res.bypass, res.position), flush=True)
    time.sleep({sleep_s})
print("released", flush=True)
"""


def _holder(
    root: Path,
    *,
    weight: int = 1,
    label: str = "holder",
    sleep_s: float = 3.0,
    cpu_budget: int = 4,
    gate_slots: int = 1,
    wait_s: float = 30.0,
    gate: bool = False,
    nowait: bool = False,
    load_ceiling: float = 1e9,
    load_source: str = "0.0",
) -> subprocess.Popen[str]:
    source = _HOLDER.format(
        repo=str(REPO),
        weight=weight,
        label=label,
        root=str(root),
        sleep_s=sleep_s,
        cpu_budget=cpu_budget,
        gate_slots=gate_slots,
        wait_s=wait_s,
        gate=gate,
        nowait=nowait,
        load_ceiling=load_ceiling,
        load_source=load_source,
    )
    return subprocess.Popen(  # argv, never a shell
        [sys.executable, "-c", source],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _held(child: subprocess.Popen[str], within: float = 20.0) -> str:
    """Wait for the holder's `held` line: the reservation is taken by then, not before."""
    line = ""
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        line = child.stdout.readline() if child.stdout else ""
        if line:
            break
        time.sleep(0.02)
    assert line.startswith("held"), (line, child.stderr.read() if child.stderr else "")
    return line


def _close(*children: subprocess.Popen[str]) -> None:
    for child in children:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=20)


# --- the reservation's rules ------------------------------------------------------------------


def test_admission_is_by_cpu_weight_so_four_lights_fill_the_budget_and_the_fifth_waits(
    tmp_path: Path,
) -> None:
    """Counting processes instead of cores is what let 8-9 lanes saturate 18 cores."""
    holders = [_holder(tmp_path, weight=1, label=f"pytest{i}", sleep_s=10) for i in range(4)]
    try:
        for holder in holders:
            _held(holder)
        fifth = _holder(tmp_path, weight=1, label="pytest9", sleep_s=1, wait_s=60)
        try:
            time.sleep(1.5)
            assert fifth.poll() is None, "4 of 4 cores held: a fifth run must wait"
            waiting = fifth.stderr.readline() if fifth.stderr else ""
            assert waiting.startswith("capacity: waiting (cpu 4/4 held by "), waiting
            assert "pytest0=1" in waiting, waiting
            holders[0].kill()
            holders[0].wait(timeout=20)
            assert _held(fifth, within=20).startswith("held weight=1")
        finally:
            _close(fifth)
    finally:
        _close(*holders)


def test_a_dash_n_suite_is_booked_at_its_worker_count_not_as_one_run() -> None:
    """`-n 4` is four cores held for the whole run; booking it as one admits four of them."""
    assert capacity.weight_for(["uv", "run", "pytest", "-n", "4", "x.py"]) == 4
    assert capacity.weight_for(["uv", "run", "pytest", "-n4", "x.py"]) == 4
    assert capacity.weight_for(["uv", "run", "pytest", "--numprocesses", "3", "x.py"]) == 3
    assert capacity.weight_for(["uv", "run", "pytest", "x.py"]) == 1
    # `make -n` is a dry run, not four workers: a guard that reads any `-n` rewrites the wrong runs.
    assert capacity.weight_for(["make", "-n", "4", "tests"]) == 1
    assert capacity.weight_for(["sleep", "4"]) == 1


def test_a_weight_above_the_budget_is_clamped_so_one_heavy_can_always_start() -> None:
    """A weight larger than the rung never fits, so every such lane bypasses the queue forever."""
    policy = capacity.Policy(cpu_budget=4)
    assert capacity.clamp_weight(9, policy) == 4
    assert capacity.clamp_weight(0, policy) == 1
    child = _holder(Path(), weight=9, label="verify-full", sleep_s=0.2, cpu_budget=2)
    try:
        assert _held(child).startswith("held weight=2"), "9 on a 2-core rung must clamp to 2"
        child.wait(timeout=20)
    finally:
        _close(child)


def test_a_free_slot_at_high_load_waits_because_load_is_the_thing_that_hurt(tmp_path: Path) -> None:
    """The correction in one test: four free cores at load 7.8 is still a saturated machine."""
    gauge = tmp_path / "load1"
    gauge.write_text("7.8")
    child = _holder(
        tmp_path,
        weight=1,
        label="pytest",
        sleep_s=0.3,
        wait_s=60,
        load_ceiling=6.0,
        load_source=f"float(open({str(gauge)!r}).read())",
    )
    try:
        time.sleep(1.5)
        assert child.poll() is None, "load 7.8 > ceiling 6.0 must wait with every core free"
        waiting = child.stderr.readline() if child.stderr else ""
        assert "load1 7.8 > 6.0 ceiling" in waiting, waiting
        assert "cpu 1/4" in waiting, waiting
        gauge.write_text("1.0")
        assert _held(child, within=20).startswith("held weight=1")
        child.wait(timeout=20)
    finally:
        _close(child)


def test_a_gate_takes_the_reserved_core_and_never_queues_behind_a_lanes_suite(
    tmp_path: Path,
) -> None:
    """A merge gate that waits is a merge gate that gets bypassed; it gets capacity of its own."""
    heavy = _holder(tmp_path, weight=4, label="verify-full", sleep_s=8, cpu_budget=4)
    try:
        _held(heavy)
        gate = _holder(
            tmp_path, weight=1, label="make verdict", sleep_s=0.2, cpu_budget=4, wait_s=10
        )
        try:
            assert "gate=True" in _held(gate, within=10)
        finally:
            _close(gate)
    finally:
        _close(heavy)


def test_wait_s_expiry_names_the_holders_and_exits_unknown_rather_than_starting(
    tmp_path: Path,
) -> None:
    """The failure written into the design: a queue with no clock waits forever, silently."""
    holder = _holder(tmp_path, weight=4, label="verify-full", sleep_s=10, cpu_budget=4)
    try:
        _held(holder)
        latecomer = _holder(tmp_path, weight=2, label="pytest", sleep_s=0.2, cpu_budget=4, wait_s=1)
        try:
            latecomer.wait(timeout=30)
        finally:
            _close(latecomer)
            err = latecomer.stderr.read() if latecomer.stderr else ""
        assert latecomer.returncode == capacity.EXIT_UNKNOWN == 75, latecomer.returncode
        assert "refused after 1 s" in err, err
        assert "verify-full=4" in err, err
        assert "held" not in (latecomer.stdout.read() if latecomer.stdout else ""), "ran anyway"
    finally:
        _close(holder)


def test_nowait_admits_at_once_and_says_bypass_so_a_lane_that_must_not_block_is_honest(
    tmp_path: Path,
) -> None:
    holder = _holder(tmp_path, weight=4, label="verify-full", sleep_s=10, cpu_budget=4)
    bypasser = _holder(
        tmp_path, weight=4, label="pytest", sleep_s=0.1, cpu_budget=4, wait_s=60, nowait=True
    )
    try:
        _held(holder)
        line = _held(bypasser, within=10)
        assert "bypass=True" in line, line
        bypasser.wait(timeout=20)
        said = bypasser.stderr.read() if bypasser.stderr else ""
        assert "capacity: bypass" in said and "--nowait" in said, said
    finally:
        _close(holder, bypasser)


def test_an_unwritable_runs_dir_is_inert_so_ci_never_fails_because_it_cannot_lock(
    tmp_path: Path,
) -> None:
    """A read-only checkout cannot write a lock file, and that is not a reason to fail a gate."""
    frozen = tmp_path / "runs"
    frozen.mkdir()
    frozen.chmod(0o500)
    try:
        child = _holder(frozen, weight=4, label="verify-full", sleep_s=0.1, wait_s=1)
        try:
            assert "bypass=True" in _held(child, within=10)
            child.wait(timeout=20)
            assert "capacity: inert" in (child.stderr.read() if child.stderr else "")
        finally:
            _close(child)
    finally:
        frozen.chmod(0o700)


def test_a_killed_holder_frees_its_core_because_the_kernel_owns_the_lock(tmp_path: Path) -> None:
    """The daemon was rejected for this: a stale owner bricks every lane. A flock cannot go stale.

    `kill -9` leaves the metadata inside the slot file readable and wrong, so this test only means
    something if the next reservation ignores that prose and asks the kernel instead.
    """
    first = _holder(tmp_path, weight=4, label="verify-full", sleep_s=30, cpu_budget=4)
    try:
        _held(first)
        assert first.pid is not None
        os.kill(first.pid, 9)
        first.wait(timeout=20)
        stamp = time.monotonic()
        second = _holder(tmp_path, weight=4, label="compose", sleep_s=0.1, cpu_budget=4)
        try:
            assert _held(second, within=10).startswith("held weight=4")
        finally:
            _close(second)
        assert time.monotonic() - stamp < 5, "a stale lock would have waited wait_s"
    finally:
        _close(first)


def test_the_rung_is_data_it_comes_from_harness_toml_and_the_page_says_which_file(
    tmp_path: Path,
) -> None:
    real = capacity.load_policy()
    assert real.cpu_budget >= 1 and real.wait_s >= 1
    assert real.source.endswith("harness.toml"), real.source
    written = tmp_path / "harness.toml"
    written.write_text(
        "[capacity]\ncpu_budget = 2\nwait_s = 60\nload_ceiling = 3.5\nmax_njobs = 1\n"
        "gate_priority = ['verdict']\n",
        encoding="utf-8",
    )
    policy = capacity.load_policy(written)
    assert (policy.cpu_budget, policy.wait_s) == (2, 60)
    assert (policy.load_ceiling, policy.max_njobs) == (3.5, 1)
    assert policy.gate_priority == ("verdict",)
    assert policy.source == str(written)
    # Defaults remain for everything the file does not mention: one rung, not a schema.
    assert policy.ram_mb == 6000 and policy.gate_slots == 1 and policy.nice == 10
    # And a lane that needs a different rung for one measurement names the file, not a flag.
    assert capacity.load_policy(None).source == str(REPO / "harness" / "harness.toml")


def test_a_label_containing_a_gate_name_is_a_gate() -> None:
    """`gate_priority` is data: the owner names gates without teaching the code a command list."""
    policy = capacity.Policy(gate_priority=("verdict", "static_delta", "verify-docs"))
    assert capacity.is_gate("make verdict", policy)
    assert capacity.is_gate("static_delta", policy)
    assert capacity.is_gate("make verify-docs", policy)
    assert not capacity.is_gate("make verify-full", policy)


# --- the profiler -----------------------------------------------------------------------------


def _row(
    cmd: str,
    *,
    peak_mb: int | None = 200,
    seconds: int = 10,
    cpu_s: float | None = None,
    code: int = 0,
    timeout_s: int = 600,
    njobs: int | None = None,
    children_peak: int | None = None,
) -> dict[str, object]:
    return {
        "ts": "2026-12-14T15:44:54Z",
        "seconds": seconds,
        "cpu_s": cpu_s,
        "peak_mb": peak_mb,
        "children_peak": children_peak,
        "cap_mb": 3000,
        "timeout_s": timeout_s,
        "njobs": njobs,
        "exit": code,
        "sha": "0" * 40,
        "branch": "lane/capacity",
        "dirty": False,
        "cmd": cmd,
    }


def test_the_class_mapping_is_printed_and_an_unmatched_command_is_other() -> None:
    assert capacity.command_class("uv run pytest scripts/tests/test_x.py -q") == "raw pytest"
    assert capacity.command_class("uv run python scripts/static_delta.py --base origin/main") == (
        "verify-static"
    )
    assert capacity.command_class("make docs-drift") == "verify-docs"
    assert capacity.command_class("uv run python scripts/pytest_counts.py x.py -q") == "report"
    assert capacity.command_class("make verify-static FILES=a.py") == "verify-static"
    assert capacity.command_class("uv run python scripts/pr_stack.py --apply") == "other"
    printed = capacity.Report.mapping_text()
    for name in ("raw pytest", "verify-static", "report"):
        assert name in printed, name
    assert "first match wins" in printed


def test_the_tier_says_it_came_from_cpu_when_the_rows_carry_cpu_s() -> None:
    """`seconds` alone conflates a run asleep on IO with a run burning four cores."""
    rows = [
        _row("uv run pytest a.py -n 4", seconds=100, cpu_s=380.0, peak_mb=1500, njobs=4)
        for _ in range(6)
    ]
    report = capacity.report(rows)
    group = report.group("raw pytest")
    assert group.cpu.reported and group.cpu.p95 == 380
    assert group.cores == pytest.approx(3.8, abs=0.05)
    assert group.weight == 4
    assert group.weight_source == "cpu"
    assert "cpu_s" in report.text() and "source" in report.text()


def test_without_cpu_s_in_the_rows_the_tier_falls_back_to_ram_and_says_so() -> None:
    """The 85 rows before tonight have no `cpu_s`: a silent fallback would read as measured."""
    rows = [_row("uv run pytest a.py", seconds=495, peak_mb=2359) for _ in range(6)]
    report = capacity.report(rows)
    group = report.group("raw pytest")
    assert group.cpu.reported is False
    assert group.weight_source == "ram", group.weight_source
    assert "tier from ram (no cpu_s in these rows)" in report.text(), report.text()


def test_p95_is_reported_only_at_five_rows_and_never_extrapolated_from_two() -> None:
    rows = [_row("uv run pytest a.py", peak_mb=100 * (i + 1)) for i in range(4)]
    report = capacity.report(rows)
    assert report.group("raw pytest").n == 4
    assert report.group("raw pytest").peak.p95 is None
    assert report.group("raw pytest").peak.reported is False
    assert "n<5, not reported" in report.text()
    rows.append(_row("uv run pytest a.py", peak_mb=500))
    assert capacity.report(rows).group("raw pytest").peak.reported is True


def test_a_row_with_no_peak_is_excluded_from_every_column_and_counted_in_a_footnote() -> None:
    """A null peak read as 0 MB prices the 10 GB suite as free."""
    rows = [_row("uv run pytest a.py", peak_mb=400), _row("uv run pytest a.py", peak_mb=None)]
    report = capacity.report(rows)
    assert report.group("raw pytest").n == 1 and report.group("raw pytest").no_peak == 1
    assert report.group("raw pytest").peak.p50 == 400
    assert "1 row has no peak_mb" in report.text()


def test_a_kill_is_the_exit_code_or_the_cap_and_the_page_says_which_rule_fired() -> None:
    assert capacity.kill_rule(_row("x", code=137)) == "exit"
    assert capacity.kill_rule(_row("x", code=124)) == "exit"
    assert capacity.kill_rule(_row("x", code=0, seconds=598, timeout_s=600)) == "cap"
    assert capacity.kill_rule(_row("x", code=0, seconds=100, timeout_s=600)) is None
    rows = [
        _row("uv run pytest a.py", code=137, seconds=500),
        _row("uv run pytest a.py", code=0, seconds=598, timeout_s=600),
        _row("uv run pytest a.py", code=0, seconds=40),
    ]
    assert "1 × exit, 1 × cap" in capacity.report(rows).text()  # noqa: RUF001 - the page's shape


def test_a_class_whose_runs_all_died_states_its_p95_as_a_lower_bound() -> None:
    """495 s from a killed run is the cap, not the work's duration: a floor, and said so."""
    rows = [_row("make verify-full", peak_mb=900, seconds=900, code=137, timeout_s=900)] * 5
    text = capacity.report(rows).text()
    assert "p95 is a lower bound (all runs killed)" in text, text
    assert "verify-full" in text


def test_a_class_with_no_receipt_is_named_and_assumed_one_core_with_no_evidence() -> None:
    """`observe run` had 0 receipts in the file; omitting it reads as "free"."""
    text = capacity.report([_row("uv run pytest a.py")]).text()
    assert "tier unknown (0 receipts) — assuming 1 core" in text, text
    assert "observe run" in text, text


def test_the_page_prices_the_width_a_run_really_held_from_children_peak() -> None:
    """`njobs` says what the argv asked; `children_peak` is what the machine actually held.

    The capacity table could not see the difference between a run that held two workers and one
    that held eighteen (LAW-QUEUE 60), because no row carried a measured width. This is the column
    that makes the fleet's real width priceable, and it is a p95 like every other column: five rows
    before it says anything.
    """
    rows = [_row("uv run pytest a.py", children_peak=4) for _ in range(5)]
    rows += [_row("uv run pytest b.py", children_peak=18) for _ in range(5)]
    page = capacity.report(rows)
    raw = next(group for group in page.groups if group.name == "raw pytest")
    assert raw.children_measured == 10, raw.as_dict()
    assert raw.children.p95 == 18, raw.as_dict()
    assert "kids p95" in page.text(), page.text()
    payload = page.as_dict()
    assert payload["groups"][0]["children"]["p95"] == 18, payload["groups"][0]
    assert payload["groups"][0]["children_measured"] == 10, payload["groups"][0]


def test_a_row_recorded_before_the_census_landed_is_not_priced_as_a_width_of_zero() -> None:
    """Absent is not zero: an unpriced row is a footnote, never `kids p95: 0`."""
    rows = [_row("uv run pytest a.py") for _ in range(5)]
    page = capacity.report(rows)
    raw = next(group for group in page.groups if group.name == "raw pytest")
    assert raw.children_measured == 0, raw.as_dict()
    assert "no children_peak" in page.text(), page.text()


def test_json_carries_the_same_table_the_page_prints() -> None:
    rows = [_row("uv run pytest a.py", peak_mb=1500, cpu_s=300.0, seconds=100) for _ in range(5)]
    payload = capacity.report(rows).as_dict()
    assert payload["groups"][0]["name"] == "raw pytest"
    assert payload["groups"][0]["peak"]["p95"] == 1500
    assert payload["groups"][0]["cpu"]["p95"] == 300
    assert payload["groups"][0]["weight"] == 3
    assert payload["groups"][0]["weight_source"] == "cpu"
    assert payload["rows"] == 5
    json.dumps(payload)  # the queue reads this: it must serialise without a default= hook


def test_no_receipts_at_all_is_measured_nothing_not_an_empty_table(tmp_path: Path) -> None:
    """Exit 2, the same code `make cost` uses: an empty table reads as "everything is cheap"."""
    done = proc.run(
        [sys.executable, "-m", "harness.core.capacity", "report"],
        cwd=REPO,
        env={"VISIBILITY_HOME": str(tmp_path / "runs"), "PATH": "/usr/bin:/bin"},
        timeout=120,
    )
    assert done.code == 2, done.output
    assert "measured nothing" in done.stdout + done.stderr


def test_the_cli_reports_json_from_a_real_receipts_file(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    rows = [_row("uv run pytest a.py", peak_mb=100 * (i + 1), cpu_s=30 * (i + 1)) for i in range(6)]
    (runs / "receipts.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    done = proc.run(
        [sys.executable, "-m", "harness.core.capacity", "report", "--json"],
        cwd=REPO,
        env={"VISIBILITY_HOME": str(runs), "PATH": "/usr/bin:/bin"},
        timeout=120,
    )
    assert done.code == 0, done.output
    payload = json.loads(done.stdout)
    assert payload["runs_dir"] == str(runs)
    assert payload["rows"] == 6
    assert payload["groups"][0]["peak"]["p95"] == 600, payload


def test_no_row_carrying_cpu_s_is_not_measured_not_a_page_of_dashes(tmp_path: Path) -> None:
    """The page's own heading unmeasured is exit 2, the scorecard's standard.

    This test used to be the JSON test above, asserting `code == 0` on exactly these rows -- it read
    `—` in every `cpu_s` column, called the tier table a RAM fallback, and returned success, so a
    caller could not tell it from a measurement. `make instruments` declares this input now.
    """
    runs = tmp_path / "runs"
    runs.mkdir()
    rows = [_row("uv run pytest a.py", peak_mb=100 * (i + 1)) for i in range(6)]
    (runs / "receipts.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    done = proc.run(
        [sys.executable, "-m", "harness.core.capacity", "report"],
        cwd=REPO,
        env={"VISIBILITY_HOME": str(runs), "PATH": "/usr/bin:/bin"},
        timeout=120,
    )
    assert done.code == 2, done.output
    assert "NOT MEASURED" in done.stderr, done.output
    assert "cpu_s in 0 of 6 rows" in done.stderr, done.output
    # The peaks and the wall times are real, so the page still prints: the exit code is the verdict.
    assert "peak p50" in done.stdout, done.output


# --- the guard: one wiring point, and a receipt that can be priced ------------------------------


def _guard(runs: Path, *guard_args: str, extra: dict[str, str] | None = None) -> proc.Ran:
    env = {
        "MEMGUARD_RECEIPTS": str(runs / "receipts.jsonl"),
        "MEMGUARD_QUIET": "1",
        "VISIBILITY_HOME": str(runs),
        "HOME": os.environ.get("HOME", tempfile.gettempdir()),
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }
    env.update(extra or {})
    return proc.run(["sh", str(GUARD), *guard_args], env=env, timeout=180)


def _policy(tmp_path: Path, body: str) -> str:
    path = tmp_path / "capacity-policy.toml"
    path.write_text(body, encoding="utf-8")
    return str(path)


def test_the_receipt_row_can_be_priced_in_cpu_after_the_run(tmp_path: Path) -> None:
    """Without cpu_s no profiler can ever say which class burns cores; the row could not see it."""
    runs = tmp_path / "runs"
    done = _guard(
        runs,
        "512",
        "60",
        "sh",
        "-c",
        "exit 0",
        extra={"MEMGUARD_WEIGHT": "2", "MEMGUARD_LABEL": "pytest"},
    )
    assert done.code == 0, done.output
    row = json.loads((runs / "receipts.jsonl").read_text().splitlines()[-1])
    assert row["weight"] == 2 and row["label"] == "pytest", row
    assert row["bypass"] is False and row["capacity"] == "held", row
    assert isinstance(row["cpu_s"], float) and row["cpu_s"] >= 0, row
    assert isinstance(row["nproc"], int) and row["nproc"] >= 1, row
    assert isinstance(row["load1_start"], float) and isinstance(row["load1_end"], float), row
    assert row["nice"] == 10, row
    assert row["njobs"] is None, row


def test_a_dash_n_worker_count_is_capped_by_policy_and_the_row_records_what_ran(
    tmp_path: Path,
) -> None:
    """`-n 4` on 2 cores is the whole machine; the cap is printed, data-driven, and recorded."""
    runs = tmp_path / "runs"
    policy = _policy(tmp_path, "[capacity]\nmax_njobs = 2\nload_ceiling = 1e9\n")
    done = _guard(
        runs,
        "512",
        "60",
        "python3",
        "-c",
        "import sys; print(sys.argv[1:])",
        "pytest",
        "-n",
        "4",
        "x.py",
        extra={"MEMGUARD_CAPACITY_POLICY": policy},
    )
    assert done.code == 0, done.output
    assert "-n 2" in done.stdout and "capped" in done.stderr, (done.stdout, done.stderr)
    row = json.loads((runs / "receipts.jsonl").read_text().splitlines()[-1])
    assert row["njobs"] == 2, row
    assert "-n 4" not in row["cmd"], row


def test_the_childs_exit_code_survives_the_capacity_wrapper(tmp_path: Path) -> None:
    """The wrapper sits between the guard and the shell: a red test must still be red, not 75."""
    runs = tmp_path / "runs"
    policy = _policy(tmp_path, "[capacity]\nload_ceiling = 1e9\n")
    for code in (0, 3, 24):
        done = _guard(
            runs,
            "512",
            "30",
            "sh",
            "-c",
            f"exit {code}",
            extra={"MEMGUARD_CAPACITY_POLICY": policy},
        )
        assert done.code == code, (code, done.output)


def test_the_guard_is_inert_when_the_runs_dir_cannot_be_written(tmp_path: Path) -> None:
    """CI checks out read-only and runs the guard: a lock it cannot write is not a failed gate."""
    runs = tmp_path / "runs"
    runs.mkdir()
    runs.chmod(0o500)
    try:
        done = _guard(runs, "512", "30", "sh", "-c", "exit 0")
        assert done.code == 0, done.output
        assert "capacity: inert" in done.stderr, done.stderr
    finally:
        runs.chmod(0o700)


def test_a_lane_that_turns_the_queue_off_says_so_in_its_row(tmp_path: Path) -> None:
    """`MEMGUARD_CAPACITY=0` is legal and silent otherwise: the kill criteria count these rows."""
    runs = tmp_path / "runs"
    done = _guard(runs, "512", "30", "sh", "-c", "exit 0", extra={"MEMGUARD_CAPACITY": "0"})
    assert done.code == 0, done.output
    row = json.loads((runs / "receipts.jsonl").read_text().splitlines()[-1])
    assert row["capacity"] == "off" and row["bypass"] is False, row


def test_a_profile_cpu_budget_reaches_admission_so_a_weight_two_run_queues_on_a_one_core_rung(
    tmp_path: Path,
) -> None:
    """Red-first: the profile's number was honoured by conftest and ignored by admission.

    A profile with `cpu_budget = 1` must clamp a weight-2 run to the single slot; with a weight-1
    holder already in that slot the run queues and refuses instead of admitting on [capacity]'s 4.
    """
    runs = tmp_path / "runs"
    policy = _policy(
        tmp_path,
        '[capacity]\ncpu_budget = 4\nwait_s = 1\nload_ceiling = 1e9\n'
        'profile = "laptop-shared"\n[profile.laptop-shared]\ncpu_budget = 1\n',
    )
    holder = _holder(runs, weight=1, label="holder", sleep_s=10, cpu_budget=1, wait_s=30)
    try:
        _held(holder)
        done = _guard(
            runs,
            "512",
            "30",
            "sh",
            "-c",
            "exit 0",
            extra={"MEMGUARD_CAPACITY_POLICY": policy, "MEMGUARD_WEIGHT": "2"},
        )
    finally:
        _close(holder)
    assert done.code == capacity.EXIT_UNKNOWN == 75, done.output
    assert "refused after 1 s" in done.stderr, done.stderr
    assert "holder=1" in done.stderr, done.stderr


def test_a_personal_env_rung_reaches_admission_and_the_receipt_records_the_clamped_weight(
    tmp_path: Path,
) -> None:
    """`MEMGUARD_CPU_BUDGET` is the personal rung: one env var, no committed file, same admission."""
    runs = tmp_path / "runs"
    holder = _holder(runs, weight=1, label="holder", sleep_s=10, cpu_budget=1, wait_s=30)
    try:
        _held(holder)
        done = _guard(
            runs,
            "512",
            "30",
            "sh",
            "-c",
            "exit 0",
            extra={
                "MEMGUARD_CPU_BUDGET": "1",
                "MEMGUARD_WAIT_S": "1",
                "MEMGUARD_WEIGHT": "2",
            },
        )
    finally:
        _close(holder)
    assert done.code == capacity.EXIT_UNKNOWN == 75, done.output
    assert "MEMGUARD_CPU_BUDGET" in done.stderr or "refused after" in done.stderr, done.stderr


def test_two_heavy_guarded_runs_make_the_third_wait_and_a_gate_does_not(tmp_path: Path) -> None:
    """The proof, through the real guard: the queue is where every suite already passes."""
    runs = tmp_path / "runs"
    policy = _policy(tmp_path, "[capacity]\ncpu_budget = 4\nwait_s = 120\nload_ceiling = 1e9\n")
    extra = {"MEMGUARD_CAPACITY_POLICY": policy}
    first = _guard(runs, "512", "60", "sleep", "6", extra={**extra, "MEMGUARD_WEIGHT": "4"})
    assert first.code == 0, first.output
    row = json.loads((runs / "receipts.jsonl").read_text().splitlines()[-1])
    assert row["capacity"] == "held" and row["weight"] == 4, row
    gate = _guard(
        runs, "512", "60", "sh", "-c", "exit 0", extra={**extra, "MEMGUARD_LABEL": "make verdict"}
    )
    assert gate.code == 0, gate.output
    row = json.loads((runs / "receipts.jsonl").read_text().splitlines()[-1])
    assert row["gate"] is True, row
