# capacity-rung-dynamic-1 — work log

## LOG

```jsonl
{"t": "2026-12-18T16:31:30-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "why": "floor 8b4a44baa; log body written at commit time"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_capacity.py -q -k 'profile_cpu_budget_reaches_admission'", "exit": 1, "why": "red-first: exit 0 instead of 75, profile cpu_budget ignored by admission"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_capacity.py harness/tests/test_capacity_profile.py -q", "exit": 0, "why": "owning tests green after loader/env changes"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_capacity.py harness/tests/test_capacity_profile.py scripts/tests/test_memguard.py scripts/tests/test_receipt_lane.py -q", "exit": 0, "why": "owning plus guard/receipt tests: 72 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 8b4a44baa --quiet", "exit": 0, "why": "sizes: 4 changed, 0 over budget, 0 over ceiling (after moving Policy/loaders to capacity_profile)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 8b4a44baa", "exit": 0, "why": "static delta PASS: 0 introduced, 11 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa", "exit": 0, "why": "seam exit 0: no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python -c '... load_profile() x200 ...' (with and without MEMGUARD_CPU_BUDGET=5)", "exit": 0, "why": "load timing: 1.702 ms/load plain, 1.986 ms/load with env rung"}
{"t": null, "stamp": "none", "cmd": "make sabotage (exposed 3 BASELINE RED from stale context-map)", "exit": 2, "why": "wall red: context-map.json differed after docs change; fixed with context_map.py --write"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write && --check", "exit": 0, "why": "context-map green"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh ARGS=--detach; uv run python scripts/rederive.py", "exit": 0, "why": "final refresh after last content commit; receipt in report"}
```

## Where this lane started
Floor `origin/land/final5` at `8b4a44baa`; worktree `/tmp/wt-crd1`. Branch `lane/capacity-rung-dynamic-1`.
Read the brief, `docs/harness/HEAD.md`, `HOWTO-change.md`, `CAPACITY.md`, the capacity section of
`docs/testing-visibility.md`, and the four capacity modules/tests before editing.

## Recon that paid
- Reading the callers first: `capacity_guard.main` called `load_policy(path)` while `conftest.py` called
  `load_profile()`, and `load_profile` called both `load_policy(path)` and `_tables(path)`. That was the
  whole defect (profile keys never reached admission) and the double read in one grep.
- Reading `scripts/memguard.sh`'s plan contract before touching refusal: a guard that dies before writing
  `plan` makes memguard run the child unqueued. A malformed env rung now writes a refused plan and exits 75.
- Running the profile-gap test red first: floor admitted the weight-2 run on a `[profile.laptop-shared]
  cpu_budget = 1` file (exit 0), then after the fix refused at 1 s with `holder=1` (exit 75).

## Recon that did not pay (and its price)
- Trying to keep all new policy code in `harness/core/capacity.py` hit the 700-line budget (845 lines,
  `check_sizes` red). Splitting `Policy`, `POLICY_*`, env rungs and the loaders into the existing
  `capacity_profile.py` (re-exported from `capacity.py`) cost one refactor commit and ~25 s of retested
  time; it was the right split: policy data lives with the policy loader, admission keeps the queue.
- A combined `pytest harness/tests ... scripts/tests ...` surfaced `import conftest` resolving
  `scripts/tests/conftest.py`; the root conftest is now loaded by path in `test_capacity_profile.py`.

## Dead ends / corrections
- `MEMGUARD_WAIT_REFRESH_S` was deliberately not added: `wait_refresh_s` is a queue-print cadence, not an
  owner rung and not in `harness.toml [capacity]`; the accepted table is the 8 brief rungs, and a rung-like
  typo is refused naming the env var and accepted rungs.
- Precedence needed one distinction: `MEMGUARD_CAPACITY_POLICY` / `--policy` is the explicit one-off file
  layer and outranks personal env rungs; `load_profile(path=fixture, environ={rungs})` keeps the fixture as
  the base file so env-over-profile is testable without a committed file.

## What I could not find / where I waited
- No `MEMGUARD_*` rung env vocabulary existed before; `TDT_` is refused by the app Settings, so the
  `MEMGUARD_` prefix is the one namespace and the guard's per-run names are allowlisted.
- Waited on nothing substantive; the guard tests run real processes (about 1 s per refusal test).

## The one deletion I believe in
- Deleted the second policy-file read path: `load_profile` now uses `read_tables` once and
  `policy_from_table` once; `read_tables` is the single open for both loaders (test pins one open).

## Three lines for the next lane
1. Use `load_profile(...).policy` for any new admission/report reader; `load_policy` stays the base file
   reader (env-aware, no profile) and is re-exported from `capacity.py`.
2. New scalar owner rung? Add it to `POLICY_KEYS` and (if personal) `ENV_RUNG_KEYS`; do not add per-key
   branches, and keep `MEMGUARD_` names out of `TDT_`.
3. `harness/harness.toml [capacity]` is a wall input: refresh walls detached after the last commit, commit
   only `scripts/tip_stamps.json`, then `rederive.py` clean.

## Estimates (evidenced / unevidenced)
- Load: 1.702 ms/load without env rung, 1.986 ms/load with `MEMGUARD_CPU_BUDGET=5` over 200 calls in one
  `uv run python -c` process (evidenced, measured on this worktree).
- Guard refusal tests cost ~1 s each due to `wait_s = 1`; capacity suite 55 passed in ~22 s (evidenced).
- Wall refresh cost: unevidenced until it runs after the final commit.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (brief named the owning files; grep confirmed callers)
- `make explain` — not_used (gate contracts read from the brief, Makefile and docstrings)
- `make cost` — not_used (owning tests are ~45 s and run no wide suite)
- `make verdict` — not_used (lane runs scoped verify-changed, never land-suite/verify-fast)
- `make lanes` — not_used (single lane worktree, no shared checkout edits)
