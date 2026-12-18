"""The rung is data, the clamp is at the source, and neither widens by saying nothing.

`harness/core/capacity_profile.py` is read by the root `conftest.py` on **every** pytest process,
so these tests are shaped around the three ways that can go wrong and stay quiet:

1. **A rung that does not name a width must not clamp.** `ci` leaving `pytest -n` alone is the
   only reason `laptop-shared` can be a default: an absent `max_njobs` is the mechanism, so a
   regression that falls back to `[capacity] max_njobs` (2 everywhere) has to fail here.
2. **Widening must be typed.** `laptop-solo` is four workers only when somebody spells it; the
   default, a CI env var and the owner-hold file each select by a rule a reader can predict.
3. **The line a clamp prints is the proof.** A clamp that changed a number and said nothing is
   indistinguishable from a misconfigured xdist, so its spelling is pinned, not described.

The second user is the point of the last test: a profile table that names a key this change does
not use (`nice`) still reaches the policy, so a future rung is data plus nothing.
"""

from __future__ import annotations

import os
import select
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # the same insert conftest.py makes; importlib mode has no rootdir
    sys.path.insert(0, str(ROOT))


def _root_conftest():
    """The root `conftest.py` by path: `import conftest` resolves `scripts/tests/conftest.py` in a
    combined run, which has none of the capacity hooks."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("root_conftest_under_test", ROOT / "conftest.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


from harness.core.capacity import ENV_RUNG_KEYS  # noqa: E402 - after the sys.path insert
from harness.core.capacity_profile import (  # noqa: E402 - after the sys.path insert, on purpose
    DEFAULT_PROFILE,
    PROFILES,
    clamp_workers,
    load_profile,
    select_profile,
    workers_line,
)

#: A policy file with one rung that names a width, one that names none, and one that names a key
#: this change never reads. Written here rather than read from `harness.toml` so a test failure
#: names this change instead of the fleet's current numbers.
POLICY = """
[capacity]
max_njobs = 9
cpu_budget = 4
nice = 10
profile = "laptop-shared"

[profile.laptop-shared]
max_njobs = 2
nice = 15

[profile.laptop-solo]
max_njobs = 4

[profile.ci]
"""


@pytest.fixture()
def policy(tmp_path: Path) -> Path:
    target = tmp_path / "harness.toml"
    target.write_text(POLICY, encoding="utf-8")
    return target


def test_the_repositorys_own_rungs_are_the_three_numbers_the_brief_promised() -> None:
    """The data in `harness/harness.toml`, read through the same call pytest makes."""
    shared = load_profile("laptop-shared")
    assert shared.width == 2
    assert load_profile("laptop-solo").width == 4
    # `ci` names no width: a runner has no owner whose machine a wide run can ruin.
    assert load_profile("ci").width is None


def test_a_rung_that_names_no_width_does_not_clamp(policy: Path) -> None:
    """`ci` is the rung that must leave `-n auto` alone -- and `[capacity] max_njobs` must not leak
    into it, or every runner silently becomes a two-worker runner."""
    ci = load_profile("ci", policy)
    assert ci.width is None
    assert clamp_workers(18, ci) == (18, False)


def test_an_explicit_count_above_the_rung_is_clamped_and_says_so(policy: Path) -> None:
    shared = load_profile("laptop-shared", policy)
    assert clamp_workers(18, shared) == (2, True)
    assert clamp_workers(2, shared) == (2, False)
    # xdist's "all cores minus n" spelling: clamped by magnitude, never by sign.
    assert clamp_workers(-4, shared) == (2, True)


def test_a_serial_run_is_never_made_parallel_by_a_clamp(policy: Path) -> None:
    shared = load_profile("laptop-shared", policy)
    assert clamp_workers(None, shared) == (0, False)
    assert clamp_workers(0, shared) == (0, False)


def test_the_clamp_line_names_both_numbers_and_the_rung(policy: Path) -> None:
    """The line is the evidence a receipt and a log are grepped for; its shape is the contract."""
    assert (
        workers_line(load_profile("laptop-shared", policy), 18, 2)
        == "xdist workers clamped 18 -> 2 by profile laptop-shared"
    )


def test_selection_is_named_then_ci_then_the_hold_file_then_the_default(tmp_path: Path) -> None:
    hold = tmp_path / "owner-active"
    # 1. the argument, then TDTOBS_PROFILE, win over everything -- including CI.
    assert select_profile("laptop-solo", environ={"CI": "1"}, hold=hold) == "laptop-solo"
    asked = {"TDTOBS_PROFILE": "laptop-solo"}
    assert select_profile(None, environ=asked, hold=hold) == "laptop-solo"
    # 2. a CI environment selects the rung that does not clamp.
    assert select_profile(None, environ={"CI": "true"}, hold=hold) == "ci"
    # 3. the owner-present hold file (CAPACITY-PROFILES section 3): its existence is the signal.
    hold.write_text("", encoding="utf-8")
    assert select_profile(None, environ=asked, hold=hold) == "laptop-solo"
    assert select_profile(None, environ={}, hold=hold) == "laptop-shared"
    # 4. nothing said: the `[capacity] profile` key, defaulted to the rung that protects a person.
    assert select_profile(None, environ={}, hold=tmp_path / "absent") == DEFAULT_PROFILE


def test_an_unknown_rung_is_refused_rather_than_defaulted() -> None:
    """A typo must not select a quiet default: `laptop-shard` is a two-worker run nobody planned."""
    with pytest.raises(ValueError, match="laptop-shard"):
        select_profile("laptop-shard", environ={}, hold=Path("/nonexistent/hold"))
    with pytest.raises(ValueError, match="laptop-shard"):
        select_profile(None, environ={}, hold=Path("/nonexistent/hold"), declared="laptop-shard")


def test_a_rung_may_name_any_policy_key_and_the_policy_carries_it(policy: Path) -> None:
    """The second user: `nice` is not read by this change, and it still reaches the policy.

    A future rung (`laptop-solo` wanting its own `cpu_budget`) is then a row in the table and no
    second code path -- which is the whole reason the profile is a `replace` rather than a branch.
    """
    shared = load_profile("laptop-shared", policy)
    assert shared.policy.nice == 15
    assert shared.policy.max_njobs == 2
    # The untouched keys still come from `[capacity]`, so a profile is a narrowing, not a copy.
    assert shared.policy.cpu_budget == 4
    assert load_profile("laptop-solo", policy).policy.nice == 10


def test_the_root_conftest_answers_the_question_xdist_asks(monkeypatch: pytest.MonkeyPatch) -> None:
    """The wiring, not just the helper: the hook pytest actually calls returns the rung's width."""
    conftest = _root_conftest()  # the root module; this asserts *its* answer

    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert conftest.pytest_xdist_auto_num_workers(None) == 4  # pyrefly: ignore[bad-argument-type] - the hook reads no config on this path
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    assert conftest.pytest_xdist_auto_num_workers(None) is None  # pyrefly: ignore[bad-argument-type] - None = leave xdist alone
    assert set(PROFILES) == {"laptop-shared", "laptop-solo", "ci"}


# --- a bad rung refuses; it never widens ----------------------------------------------------------
#
# §64's sixth defect, measured: `max_njobs = "two"` raised inside `load_profile`, the root
# `conftest._profile()` swallowed it (`suppress(Exception)`), and the hook answered `None` -- which
# xdist reads as "leave `-n auto` alone". So a typo in one line of `harness.toml` turned the clamp
# **off** and printed **nothing**: the machine got 18 workers and no lane saw a reason. A config a
# guard reads must refuse, because the failure mode of "ignore it" is always the wider run.

MALFORMED = """
[capacity]
profile = "laptop-shared"
max_njobs = 2

[profile.laptop-shared]
max_njobs = "two"
"""


def test_a_malformed_width_is_refused_not_read_as_no_width(tmp_path: Path) -> None:
    target = tmp_path / "harness.toml"
    target.write_text(MALFORMED, encoding="utf-8")

    # `environ={}`: CI=true or TDTOBS_PROFILE in the runner's environment legitimately selects
    # another rung; this test is about the malformed `[profile.laptop-shared]` row, not the rung
    # the runner chose (verify-fast's whole suite failed here under CI=true).
    with pytest.raises(ValueError, match="max_njobs"):
        load_profile(path=target, environ={})

    # The owner of "a rung is a whole number" is `Policy.__post_init__`, so a hand-built rung
    # cannot slip past the loader either -- and its refusal names the key, not `int("two")`.
    from harness.core.capacity import Policy

    with pytest.raises(ValueError, match="max_njobs"):
        Policy(max_njobs="two")  # pyrefly: ignore[bad-argument-type] - the refusal is the point


# --- personal env rungs: readable, typed, refused when wrong, and source-named -----------------

#: The brief's eight owner rungs, one readable env name each, exercised as data.
ENV_RUNGS = {
    "cpu_budget": ("MEMGUARD_CPU_BUDGET", "5", 5),
    "wait_s": ("MEMGUARD_WAIT_S", "60", 60.0),
    "max_njobs": ("MEMGUARD_MAX_NJOBS", "1", 1),
    "nice": ("MEMGUARD_NICE", "3", 3),
    "ram_mb": ("MEMGUARD_RAM_MB", "4000", 4000),
    "reserve_mb": ("MEMGUARD_RESERVE_MB", "1500", 1500),
    "load_ceiling": ("MEMGUARD_LOAD_CEILING", "6.3", 6.3),
    "gate_slots": ("MEMGUARD_GATE_SLOTS", "2", 2),
}


def test_the_env_rung_table_is_one_mapping_over_the_scalar_rungs() -> None:
    assert {key: env for key, (env, _, _) in ENV_RUNGS.items()} == ENV_RUNG_KEYS


def test_each_scalar_rung_parses_its_env_var_and_overrides_the_policy(policy: Path) -> None:
    for key, (env, raw, want) in ENV_RUNGS.items():
        loaded = load_profile("laptop-shared", policy, environ={env: raw})
        assert getattr(loaded.policy, key) == want, (key, env)


def test_an_unset_or_empty_env_rung_changes_nothing(policy: Path) -> None:
    plain = load_profile("laptop-shared", policy, environ={})
    for value in ("", "   "):
        loaded = load_profile("laptop-shared", policy, environ={"MEMGUARD_CPU_BUDGET": value})
        assert loaded.policy.cpu_budget == plain.policy.cpu_budget
    assert plain.policy.max_njobs == 2 and plain.policy.nice == 15


def test_a_malformed_env_rung_is_refused_naming_the_var_and_accepted_rungs(policy: Path) -> None:
    with pytest.raises(ValueError) as caught:
        load_profile("laptop-shared", policy, environ={"MEMGUARD_CPU_BUDGET": "five"})
    message = str(caught.value)
    assert "MEMGUARD_CPU_BUDGET" in message
    assert "MEMGUARD_GATE_SLOTS" in message


def test_an_unknown_rung_like_env_name_is_refused_naming_the_var_and_accepted_rungs(
    policy: Path,
) -> None:
    with pytest.raises(ValueError) as caught:
        load_profile("laptop-shared", policy, environ={"MEMGUARD_CPU_BUDGT": "5"})
    message = str(caught.value)
    assert "MEMGUARD_CPU_BUDGT" in message
    assert "MEMGUARD_CPU_BUDGET" in message and "MEMGUARD_GATE_SLOTS" in message


def test_the_guards_own_env_vocabulary_is_not_mistaken_for_a_rung(policy: Path) -> None:
    env = {
        "MEMGUARD_WEIGHT": "2",
        "MEMGUARD_LABEL": "pytest",
        "MEMGUARD_CAPACITY": "0",
        "MEMGUARD_CAPACITY_NOWAIT": "1",
        "MEMGUARD_LANE": "lane-x",
    }
    loaded = load_profile("laptop-shared", policy, environ=env)
    assert loaded.policy.cpu_budget == 4 and loaded.policy.max_njobs == 2


def test_an_env_rung_beats_the_active_profile(policy: Path) -> None:
    env = {"TDTOBS_PROFILE": "laptop-shared", "MEMGUARD_MAX_NJOBS": "1", "MEMGUARD_NICE": "3"}
    loaded = load_profile(path=policy, environ=env)
    assert loaded.name == "laptop-shared"
    assert loaded.policy.max_njobs == 1 and loaded.policy.nice == 3
    assert loaded.width == 1


def test_an_explicit_policy_file_wins_over_personal_env_rungs(tmp_path: Path) -> None:
    one_off = tmp_path / "bench.toml"
    one_off.write_text(
        '[capacity]\ncpu_budget = 2\nwait_s = 30\nload_ceiling = 1e9\nprofile = "laptop-shared"\n',
        encoding="utf-8",
    )
    env = {
        "MEMGUARD_CAPACITY_POLICY": str(one_off),
        "MEMGUARD_CPU_BUDGET": "7",
        "TDTOBS_PROFILE": "laptop-shared",
    }
    loaded = load_profile(environ=env)
    assert loaded.policy.cpu_budget == 2
    assert loaded.source == str(one_off)


def test_the_printed_policy_line_names_the_source_of_each_rung(policy: Path) -> None:
    env = {"TDTOBS_PROFILE": "laptop-shared", "MEMGUARD_CPU_BUDGET": "5"}
    loaded = load_profile(path=policy, environ=env)
    line = loaded.policy.note()
    assert "cpu_budget 5 (MEMGUARD_CPU_BUDGET)" in line, line
    assert "nice 15 (profile laptop-shared)" in line, line
    assert "gate_slots 1 (default)" in line, line


#: The real guard, so the profile/env gap is proved through admission and not only the loader.
_GUARD = ROOT / "scripts" / "memguard.sh"
_HOLDER = """
import sys, time
from pathlib import Path
sys.path.insert(0, {repo!r})
from harness.core.capacity import Policy, reserve
policy = Policy(cpu_budget=1, wait_s=30, load_ceiling=1e9)
with reserve(1, "holder", policy=policy, root=Path({root!r})) as res:
    print("held", res.weight, flush=True)
    time.sleep(10)
"""


def _holder(root: Path) -> subprocess.Popen[str]:
    source = _HOLDER.format(repo=str(ROOT), root=str(root))
    return subprocess.Popen(
        [sys.executable, "-c", source],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _held(child: subprocess.Popen[str]) -> None:
    ready = select.select([child.stdout], [], [], 20)[0] if child.stdout else []
    line = child.stdout.readline() if ready and child.stdout else ""
    assert line.startswith("held"), (line, child.stderr.read() if child.stderr else "")


def _guard(runs: Path, extra: dict[str, str]) -> subprocess.CompletedProcess[str]:
    env = {
        "MEMGUARD_RECEIPTS": str(runs / "receipts.jsonl"),
        "MEMGUARD_QUIET": "1",
        "VISIBILITY_HOME": str(runs),
        "HOME": os.environ.get("HOME", tempfile.gettempdir()),
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        **extra,
    }
    return subprocess.run(
        ["sh", str(_GUARD), "512", "30", "sh", "-c", "exit 0"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_a_profile_cpu_budget_reaches_admission_so_a_weight_two_run_queues_on_a_one_core_rung(
    tmp_path: Path,
) -> None:
    """Red-first: the profile was honoured by conftest and ignored by admission.

    A profile with `cpu_budget = 1` must clamp a weight-2 run to the one slot; with a weight-1
    holder in that slot the run queues and refuses instead of admitting on [capacity]'s 4.
    """
    runs = tmp_path / "runs"
    one_slot = tmp_path / "one-slot.toml"
    one_slot.write_text(
        "[capacity]\ncpu_budget = 4\nwait_s = 1\nload_ceiling = 1e9\n"
        'profile = "laptop-shared"\n[profile.laptop-shared]\ncpu_budget = 1\n',
        encoding="utf-8",
    )
    holder = _holder(runs)
    try:
        _held(holder)
        done = _guard(runs, {"MEMGUARD_CAPACITY_POLICY": str(one_slot), "MEMGUARD_WEIGHT": "2"})
    finally:
        holder.kill()
        holder.wait(timeout=20)
    assert done.returncode == 75, (done.returncode, done.stderr)
    assert "refused after 1 s" in done.stderr, done.stderr
    assert "holder=1" in done.stderr, done.stderr


def test_a_personal_env_rung_reaches_admission_from_one_env_var(tmp_path: Path) -> None:
    """`MEMGUARD_CPU_BUDGET`: one personal env var, no committed file, same admission."""
    runs = tmp_path / "runs"
    holder = _holder(runs)
    try:
        _held(holder)
        done = _guard(
            runs,
            {"MEMGUARD_CPU_BUDGET": "1", "MEMGUARD_WAIT_S": "1", "MEMGUARD_WEIGHT": "2"},
        )
    finally:
        holder.kill()
        holder.wait(timeout=20)
    assert done.returncode == 75, (done.returncode, done.stderr)
    assert "refused after 1 s" in done.stderr, done.stderr


def test_load_profile_reads_the_policy_file_once(
    policy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opens: list[Path] = []
    original = Path.open

    def counting(self: Path, *args: object, **kwargs: object):
        if self.resolve() == policy.resolve():
            opens.append(self)
        return original(self, *args, **kwargs)  # pyrefly: ignore[no-matching-overload] - pass-through

    monkeypatch.setattr(Path, "open", counting)
    load_profile("laptop-shared", policy, environ={})
    assert len(opens) == 1, opens


def test_admission_and_conftest_agree_on_the_same_number_from_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from harness.core.capacity import clamp_weight, rewrite_njobs

    conftest = _root_conftest()

    monkeypatch.delenv("MEMGUARD_CAPACITY_POLICY", raising=False)
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    monkeypatch.setenv("MEMGUARD_CPU_BUDGET", "5")
    monkeypatch.setenv("MEMGUARD_MAX_NJOBS", "1")
    loaded = load_profile()
    assert loaded.policy.cpu_budget == 5
    assert conftest.pytest_xdist_auto_num_workers(None) == 1  # pyrefly: ignore[bad-argument-type]
    argv, jobs, capped = rewrite_njobs(["pytest", "-n", "4", "x.py"], loaded.policy)
    assert jobs == 1 and capped and "-n" in argv and "1" in argv
    assert clamp_weight(4, loaded.policy) == 4


def test_a_malformed_rung_stops_the_pytest_run_instead_of_widening_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hook is where the swallow lived, so the refusal is proved there.

    `pytest.UsageError` is pytest's own "your configuration is wrong" channel: exit 4, the message
    printed, no collection, no workers. The alternative -- `None` from the hook -- is the 18-worker
    run nobody notices.
    """
    conftest = _root_conftest()

    target = tmp_path / "harness.toml"
    target.write_text(MALFORMED, encoding="utf-8")
    monkeypatch.setattr(
        conftest, "_capacity_profile", lambda: load_profile(path=target, environ={}), raising=True
    )

    with pytest.raises(pytest.UsageError, match="max_njobs"):
        conftest.pytest_xdist_auto_num_workers(None)  # pyrefly: ignore[bad-argument-type] - the refusal is the point
