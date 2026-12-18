# Capacity: a queue for heavy runs, and rungs the owner sets

**TL;DR:** the scarce resource is CPU, the rungs are the owner's, and the target is **waves not a ratio** — `wall <= ceil(sum(weight) / budget) x 1.15`, because a budget of 3 makes two waves out of six weight-2 runs by arithmetic. The queue is advisory-but-honest: it says what it waits for, and any lane can bypass it and say so.

**The measured problem.** Tonight eight to nine lanes ran at once: peaks of **2 359 MB** and **1 231 MB** for single
suites, a **10 047 MB** whole-suite run under `-n 4`, load averages of **31–33** on 18 cores, and three runs killed at
500/900 s caps. Lanes waited 100–400 s on a shared suite; one job lost 45 minutes to a registry collision. Receipts now
record exactly what each guarded run cost (`peak_mb`, `seconds`, `exit`, `sha`, `branch`) — 84 rows, 1 130 s — so the
capacity question can be answered with data instead of a guess.

**What we should NOT build.** A scheduler daemon, a job runner, or anything that owns the process tree. That is a
platform, it fails closed, and a stale owner blocks every lane. The queue must be **advisory-but-honest**: it tells you
what it is waiting for, and any lane can bypass it and say so.

## Correction (owner's ruling, 17:2x): the scarce resource is CPU, not RAM

The rungs the owner wants are **CPU** ones: tests were saturating the machine and slowing *their* work, while the peak
RSS numbers (2.3 GB) never actually hurt. RAM stays measured, because a kill at the cap is a real failure — but the policy
that governs admission is CPU:

| rung | default | what it changes |
|---|---|---|
`cpu_weight` per class | measured `cpu_s` (utime+stime) p95 | admission is `sum(cpu_weight) <= cpu_budget`; a `-n 4` suite is weight 4, a single-file pytest is 1 |
`cpu_budget` | **5** of 18 cores (owner rung, 18 Dec) | how many cores the agent fleet may hold at once; a person narrows it for one shell with `MEMGUARD_CPU_BUDGET` below |
`load_ceiling` | **0.35 × nproc ≈ 6.0** | a reservation whose start would push load1 above this **queues even if a slot is free** |
`max_njobs` | **2** | `pytest -n` is capped in two places: `memguard.sh`'s argv rewrite for guarded runs, and the root `conftest.py` for a lane that typed `uv run pytest -n auto` directly (below) |
`nice` | **+10** (`nice -n 10`) | a suite never outranks the owner's editor/build; ionice on Linux |
`ram_mb` / `reserve_mb` | 6 000 / 2 000 | unchanged, still a hard cap on a single run |

**New receipt fields, because the old row could not see CPU:** `cpu_s` (`ru_utime + ru_stime` of the child, from
`os.wait4`/`resource.RUSAGE_CHILDREN`), `load1_start`, `load1_end`, `nproc`, `njobs` (parsed from `-n N` or `TDT_NJOBS`).
`seconds` alone conflated *waiting* with *burning*: a run that spent 300 s asleep on IO looked exactly like one that took
four cores for 300 s. That conflation is why the first capacity table would have recommended the wrong rung.

**Admission, restated in CPU terms:** `reserve(cpu_weight)` waits while `sum(held cpu_weight) + mine > cpu_budget` **or**
`load1 > load_ceiling`. The waiting line names both: `capacity: waiting (cpu 4/4 held by verify-full=4) · load1 7.8 > 6.0
ceiling · 40 s / 900 s`. A queue that ignores load would hand out four slots to four CPU-bound suites and reproduce exactly
the slowdown this lane exists to prevent.

## The design: one reservation, one policy file, one queue line

```
memguard.sh  ──▶  capacity.reserve(weight, label)  ──▶  slot files under <runs>/capacity/
                                                        ├─ policy: harness.toml [capacity]
                                                        ├─ queue:  <runs>/capacity/queue.jsonl
                                                        └─ receipts: what it actually cost
```

1. **A slot is a file** (`<runs>/capacity/slot-<n>.lock`) taken with `flock` and held for the life of the child. No
   daemon, no socket, no process to die: the kernel releases the lock when the holder exits, **including on SIGKILL**.
   That single property is why this is safe where a daemon is not.
2. **Reservation is by weight, not by count.** Each command declares a tier — `light` (≤ 300 MB, ≤ 60 s),
   `medium` (≤ 1 200 MB, ≤ 300 s), `heavy` (> 1 200 MB or unbounded) — and a weight (`1`, `2`, `4`). The policy is data:

   ```toml
   [capacity]
   ram_mb       = 6000     # what a run may use
   reserve_mb   = 2000     # never allocated: the owner's own work + the OS
   slots        = 2        # how many weights can run at once
   wait_s       = 900      # queue rather than refuse; then say why it is giving up
   ```
   A run is admitted when **sum(active weights) + my weight ≤ slots**; otherwise it **queues**, prints its position, and
   proceeds when a slot frees. Capacity is a *rung* the owner can turn (6 000 → 4 000 when they are doing something
   interactive), not a compiled constant.
3. **Tiers are measured, not declared on faith.** The default weight of a command comes from **receipts**: the p95
   `peak_mb` of that command's last N runs, rounded up to the nearest tier. A command with no receipts is `unknown` →
   it gets the `heavy` weight (conservative) and prints `tier unknown (0 receipts) — assuming heavy`. That is how
   `--frames`' phone compose, `make verify-full`, and a `-n 4` suite stop being surprises.
4. **A queue line, not a lock screen.** While waiting it prints one line and refreshes:
   `capacity: waiting for 2 slots (3 active: verify-full=4, compose=2, pytest=1) · position 2 · 40 s so far`. `--nowait`
   runs anyway and records `bypass` in the receipt, so a lane that must not block is honest rather than silent.
5. **Gates get a reserved rung.** A merge gate is never queued behind a lane's suite: the policy names gate commands
   (`verdict`, `static_delta`, `verify-docs-prose`) as `priority = "gate"`, and they take a reserved weight slot. A gate
   that cannot start says so and exits `unknown`, never `pass`.

## The clamp at the source: profiles, and the child that outlives its lane

**Two mechanisms killed the machine while CPU and RAM looked fine at a glance** (LAW-QUEUE §60), and neither is a leak:

1. **`-n auto` × lanes.** The clamp lived in `scripts/memguard.sh`, so a lane that typed `uv run pytest -n auto` **directly**
   got one worker per core, per lane. Nine lanes × 18 workers is a fork bomb no single `ps` view shows. Measured tonight:
   the same file, the same command, `-n auto` → **18 workers** under `TDTOBS_PROFILE=ci` and **2** under the default rung.
2. **Orphans outlive their lane.** A background job kept running after the agent that started it ended (`j362`, `j383`),
   and a killed agent reparents its `pytest` tree to `launchd`. Repeated freezes × relaunches **accumulate** them.

### Profiles: a rung the machine is on, selected once and printed

`harness/core/capacity_profile.py` reads `[profile.<name>]` from `harness/harness.toml`; **both readers** use
`load_profile(...).policy` — the root `conftest.py` clamps `pytest -n` at the selected rung through xdist's own hook
(before any worker is forked) and admission (`capacity_guard.main`) takes the same `Policy`, so any policy key in a
profile (`cpu_budget`, `nice`, `wait_s`, …) reaches both:

```toml
[capacity]
profile = "laptop-shared"   # the rung when nothing else says otherwise
[profile.laptop-shared]
max_njobs = 2               # a human is at this machine
[profile.laptop-solo]
max_njobs = 4               # the owner is away; reached by NAMING it
[profile.ci]                # names no width = does not clamp (a runner has no owner to protect)
```

Selection, first match wins: `TDTOBS_PROFILE` → `CI=1` → the hold file `~/.tdt/owner-active` → `[capacity] profile`. The last
one defaults to `laptop-shared`, **not** `laptop-solo`: a rebooted machine or a ninth relaunched lane must not be able to
*widen* the fleet by saying nothing, and widening is a typed decision that shows up in the receipt. An unknown name is a
refusal (`unknown profile 'laptop-shard': … must name one of …`), never a quiet default.

**Personal rungs are env vars, one per scalar `[capacity]` key.** Set one for your shell and nothing is committed;
the value is typed by `Policy` and the printed policy line names its source per rung, e.g.
`cpu_budget 5 (MEMGUARD_CPU_BUDGET)`. **Precedence, highest first:** explicit `--policy` /
`MEMGUARD_CAPACITY_POLICY` file > `MEMGUARD_<RUNG>` env vars > active `[profile.*]` > repo
`harness.toml [capacity]` > code defaults. Unset or empty changes nothing; a malformed value or an unknown
`MEMGUARD_*` rung-like name is refused, naming the env var and the accepted rungs.
`TDTOBS_PROFILE` remains the profile selector and `MEMGUARD_WEIGHT`/`MEMGUARD_LABEL`/`MEMGUARD_CAPACITY*` are unchanged.

| env var | rung | what it is for (one sentence) |
|---|---|---|
| `MEMGUARD_CPU_BUDGET` | `cpu_budget` | Cores the fleet may hold at once; lower it when your own work needs the machine. |
| `MEMGUARD_WAIT_S` | `wait_s` | How long a run queues before refusing unknown, instead of starting anyway. |
| `MEMGUARD_MAX_NJOBS` | `max_njobs` | The `pytest -n` width cap both `memguard.sh` and `conftest.py` obey. |
| `MEMGUARD_NICE` | `nice` | `nice` increment for a guarded child, so a suite never outranks your editor or build. |
| `MEMGUARD_RAM_MB` | `ram_mb` | One run's hard memory cap: memguard kills at it. |
| `MEMGUARD_RESERVE_MB` | `reserve_mb` | Memory never allocated, kept for your own work and the OS. |
| `MEMGUARD_LOAD_CEILING` | `load_ceiling` | Absolute `load1` above which a run queues even with a free core (0 = off). |
| `MEMGUARD_GATE_SLOTS` | `gate_slots` | Reserved slots for merge gates, so a gate never queues behind a suite. |

`gate_priority` and `tier_overrides` are structured tables, not env rungs.

**The line is the proof**, printed once per clamped run (a worker never prints it; it inherits its width):

```
xdist workers clamped 18 -> 2 by profile laptop-shared
```

It clamps width and nothing else — selection, order and results are untouched, which is why the tests in
`harness/tests/test_capacity_profile.py` assert the *numbers* (`18 → 2`, `-4 → 2`, `0 → 0`, `ci → 18 untouched`) and the
line's spelling, not a pass count.

**A rung that cannot be read refuses the run; it never widens it.** `max_njobs = "two"` (a typo, one character) used to
raise inside `load_profile`, and the root `conftest._profile()` swallowed it — so the hook answered `None`, which xdist
reads as *leave `-n auto` alone*, and the machine got **18 workers with no line printed**. Two absences that used to look
alike are now different answers: an **absent module** is no clamp (a lane without this module still runs), and a
**malformed rung** is `pytest.UsageError` — exit 4, one line naming the key, zero workers:

```
ERROR: capacity profile: max_njobs must be a whole number, not 'two'
```

`Policy.__post_init__` is the one owner of "these rungs are whole numbers", so the refusal names the key for `cpu_budget`
and `gate_slots` too. Proved on the real command by editing `harness/harness.toml` and running the clamp's own test file:
`exit 4`, `0` worker lines. **What it cannot see:** it refuses a value that is not a number; it cannot know that `2` is the
wrong width for this machine — that judgement is the rung's, and the receipt is where it is checked.

**What the clamp cannot see:** it clamps the width of a pytest process, not the number of pytest processes. Nine lanes
at `-n 2` is still 18 workers — and a tree whose lane is gone is not clamped at all, because nothing is there to read a
profile. That is mechanism 2 below, and it has its own command.

### The other half: `make reap`, for the children that outlive their lane

A killed agent reparents its `pytest` tree to `launchd` and the tree keeps running: two background jobs were measured
still running after the lane that started them ended, and *freeze × relaunch* accumulates them. `make reap`
(`scripts/reap.py`) names them and kills nothing by default:

```
$ make reap
reap: 1 candidate(s), 15 MB, oldest 22s
  pid 18196       22s    15 MB  parent gone (ppid 1)       /private/tmp/reap-proof  .venv/bin/python -c import time; time.sleep(300)
reap: nothing killed — 1 candidate(s) listed. Pass --execute (or `make reap ARGS=--execute`) to end them.

$ make reap ARGS=--execute
reaped 1 process(es), 15 MB
```

Two rules, and the weaker one says so. **Rule 1** is a proof: `ppid` 1 means whatever asked for the process is dead.
**Rule 2** is silence: no live claim in the lane ledger *and* no commit in 30 minutes, because a live lane commits
inside ten by rule. So `--execute` ends rule-1 rows, and ending a rule-2 row also needs `--quiet-worktrees` — a missed
orphan costs memory, a killed live suite costs the work.

**A process whose lane holds a live claim is never touched**, under either rule: `make reap` inside this lane's own
claimed worktree printed `reap: nothing to reap (1 process(es) under a live claim, kept)` over a planted orphan. That guard
is the reason this can run unattended, and it is why `make ops` runs `make reap ARGS=--execute` as **step 1** — the
supervisor is the one command that already knows what the night should leave behind, and the receipt line becomes its page
row (`- \`reap\` ok 2.1 s — reaped 3 process(es), 412 MB`).

**The shape of the receipt.** `workers` is the width the lane **asked for** (`-n 18` → `18`, `-n auto` → `null`, since
`auto` is symbolic), `njobs` is the width the guard let run, and `children_peak` is the largest number of descendants the
guard's census saw while the child lived. The three together are the story this table could not read before — one real row
from a guarded `-n 18` run on this tree (a 1 s run, so the census caught the startup window rather than a steady state):

```json
{"cmd": "uv run pytest harness/tests/test_capacity_profile.py -q -n 2 …", "njobs": 2, "workers": 18, "children_peak": 1, …}
```

the lane asked for 18, the guard allowed 2, and the census counted 1 descendant at its 0.4 s sample. A 12 s run of
`harness/tests/test_capacity.py` recorded `children_peak: 11` on the same mechanism (a suite that spawns its own children),
so the number is a measurement of the tree and not a constant of the guard. It costs one `ps` per second — 12 ms on a
machine with 800 processes — plus at most 0.2 s before a finished run is reported.

## Why it is worth pursuing, and the cheap version first

**Yes — but phased, and the first phase is a measurement, not a mechanism.**

- **Phase 0 (1 lane, no new failure mode):** a *profiler* over receipts — `make capacity-report` printing, per command
  group, n · p50/p95 peak · p50/p95 seconds · kill rate. That gives the tiers and the rungs a name. Today the tiers are
  guesses in this file; receipts can replace them.
- **Phase 1 (~120 lines, `harness/core/capacity.py`):** the `flock` slot files + policy file + one queue line, wired
  into `memguard.sh` only. Every heavy run already goes through it, so one wiring point covers suites, composes and
  `observe run`.
- **Phase 2 (only if phase 1 holds):** weights from receipts automatically, `--nowait`, and a per-lane fair share so one
  lane cannot take both slots with two heavy runs.

**The kill criteria, written now:** if a stale slot ever blocks a lane for more than the `wait_s` (kernel locks make
that close to impossible), or if lanes bypass it more than a third of the time, the mechanism is deleted and the policy
number stays as documentation. **A queue nobody waits in is a comment with a semaphore around it.**

## The target is waves, not a ratio (owner's ruling, 15 Dec, merged from `LAW-QUEUE.md` §45)

`capacity-acceptance` measured on the real machine: **owner latency +2.8 ms** with 1–8 core-units wanted (the governor
works), admission and bypass pass, the profile appears in both records — and **throughput 2.11×** against the brief's
**1.4×** limit. The cause is arithmetic, not a defect: `cpu_budget = 3`, six runs of weight 2 → `ceil(6/3) = 2` waves, so
**2× is the floor for that budget**. `laptop-solo` measured 1.21–1.41×, isolating the queue's own overhead at
**+0.2–0.4×**.

**Ruling:** keep `laptop-shared` at **3 cores** — protection is the point, and the owner's latency is the number that
matters — and replace the ratio with the physically correct target, printed on the waiting line as
`wave 1 of 2 (budget 3 · 6 runs of weight 2)`:

    wall <= ceil(sum(weight) / budget) x 1.15

Add **`laptop-shared-plus`** at **5 cores** for "reading but not editing", selected by `TDTOBS_PROFILE`. **Provisional in
`docs/decisions.md`; the reversal trigger is the owner feeling the latency, not a ratio** — a target a correct design
cannot miss, and cannot hit by being wrong, is not a target.

## What it does not solve, and must say

- It cannot stop a lane that bypasses `memguard.sh` for **admission** — but the *width* is now clamped at the source
  (`conftest.py` + profiles above), so the fork-bomb half of that bypass is closed. Nine lanes at `-n 2` is still 18
  workers; admission plus `make reap` are the other two thirds, and neither is a fence.
- It cannot see another user's processes, so `reserve_mb` is a promise, not a fence.
- It does not make a run cheaper; 37 % of a compose was an unasked frame that `--frames` already fixed. **Queueing is for
  when the work is legitimately concurrent**, not a substitute for making it smaller.
