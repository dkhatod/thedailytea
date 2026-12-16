# The verification cache — keyed by content, not by time

**The idea, sharpened.** You asked for "test what changed since the last run". The right key is not time and not a commit — it is
**content**. A test result is reusable exactly when *its inputs* hash the same: the test's blob, every source blob it executes, its
fixture blobs, and the environment. That is the rule build systems settled on (Bazel, Nix) because it is the only one that survives
a rebase, a checkout switch, or a run that happened on another worktree.

**And the baseline is the last *run*, not `HEAD`.** In a dev loop the interesting question is "what did I change since I last saw a
green", which is a *working-tree* comparison (hash the file contents, not the index) — the case a commit-based selector gets wrong
in both directions: it re-runs what you already verified, and it skips your uncommitted edits.

## The record

`<runs>/verified.jsonl`, append-only, one row per **test node** actually run:

```json
{"node": "harness/tests/test_scorecard.py::test_the_guard_reds_with_the_diff_when_a_captured_value_moved",
 "closure": ["sha:test_scorecard.py","sha:scorecard/facts.py","sha:scorecard/__init__.py","fixture:studies.json"],
 "closure_hash": "b7c1…", "env_hash": "e9a0…", "exit": 0, "run": "20261214T190030-2af80c57c6", "ts": "…"}
```

`closure` comes from what we already have: **the lake's `run_blobs`** (which blobs a test executed) plus the import/coverage edges
from the impact graph. `env_hash` covers python version, `uv.lock`, the `TDT_*` parameter set, and the DB schema hash — the incident
where `TDT_LANE` broke a pinned test is the proof that env must be an input.

## The gate

**No target does this today.** `make verify-fast` runs the whole suite on every call; the cache is the proposal that
would turn it into: **changed blobs (working tree vs the last verified snapshot) → closure → drop any test whose
`(closure_hash, env_hash)` is already green → run the rest.** Everything skipped is **printed with the row that justified it**
(`skipped 12: closure unchanged since run 20261214T190030`), because a silent skip is a lie with good manners.

## The four hazards, and the mechanism for each

| hazard | why the cache makes it worse | mechanism |
|---|---|---|
**flakiness** | a cached pass can be wrong: clocks, ports, `pytest-randomly`, DB state | cache only tests that have never failed without a code change; re-run a **2 % random sample** each gate (`probation`), and any probation failure evicts the whole node's descendants |
**graph blindness** | dispatch edges the graph cannot see become *permanently* skipped | the `warned (co-change)` set is always run at a lower cadence, and a **weekly full run** keeps the cache honest (its cost is already 284 s) |
**environment drift** | identical blobs, different result | `env_hash` as an input; a drift in the lockfile or a `TDT_*` name invalidates everything, loudly |
**tests that assert on the repo, not on inputs** | `test_the_committed_page_is_current` depends on a *generated* file | generated artefacts are inputs too (the page's blob), or the test is marked `whole-tree: true` and never cached |

## A second payoff: the cache is also the flake detector

**Same inputs, different exit** is a query over `verified.jsonl`, so the mechanism built for speed is the same one that finds our
flakes. `FLAKES.md` turns that into a policy: detect → quarantine with an expiry → fix the root cause or replace the test → never
retry. **A retry converts a defect into a probability and hides the input.**

## The metric that decides whether it ships

Not "how many tests did we skip" — **how many skips were wrong**. Two numbers, both cheap:

- **waste** = tests re-run whose closure was unchanged and that found nothing (what the cache saves);
- **false skip** = a test that would have failed but was skipped. **Its oracle is mutation**: inject `k` mutants per gate at ~1 %
  of the closure, and require the skip decision to be identical to a full run's. **A cache that cannot be scored on false skips is
  a way to defer failures, not to save time.**

**Ship criterion:** waste ≥ 60 % reduced **and** false-skip rate ≤ 0.5 % over ≥ 20 gates, with the weekly full run as the backstop.
Below that, `make verify-fast` keeps today's behaviour and the cache is a *report* (`make verified`, planned), not a decision.

## Why this is the right ambition
The impact graph answers *"what could this change break"*; the verification cache answers *"what have I already proved"*. Together
they are the two halves of incremental trust — and neither is a smaller suite, which is the wrong answer everyone reaches for.
