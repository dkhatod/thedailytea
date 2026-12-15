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
`cpu_budget` | **4** of 18 cores | how many cores the agent fleet may hold at once; 2 when the owner is working interactively |
`load_ceiling` | **0.35 × nproc ≈ 6.0** | a reservation whose start would push load1 above this **queues even if a slot is free** |
`max_njobs` | **2** | `pytest -n` is capped by policy (env `PYTEST_XDIST_AUTO_NUM_WORKERS`); `-n 4` becomes `-n 2` with a printed note |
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

Add **`laptop-shared-plus`** at **5 cores** for "reading but not editing", selected by `TDT_PROFILE`. **Provisional in
`docs/decisions.md`; the reversal trigger is the owner feeling the latency, not a ratio** — a target a correct design
cannot miss, and cannot hit by being wrong, is not a target.

## What it does not solve, and must say

- It cannot stop a lane that bypasses `memguard.sh` — only the *guard* can be admission-controlled.
- It cannot see another user's processes, so `reserve_mb` is a promise, not a fence.
- It does not make a run cheaper; 37 % of a compose was an unasked frame that `--frames` already fixed. **Queueing is for
  when the work is legitimately concurrent**, not a substitute for making it smaller.
