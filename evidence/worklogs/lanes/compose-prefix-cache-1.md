# compose-prefix-cache-1 — work log

## LOG
```jsonl
{"t": "13:00", "stamp": "observed", "why": "lane start"}
{"t": "14:49", "stamp": "observed", "cmd": "uv run python scripts/probes/compose_bench.py --n 5 --label tip-final2 --out /tmp/bench-final2", "exit": 0}
{"t": "14:50", "stamp": "observed", "cmd": "uv run pytest -q backend/tests/test_curated_flow_prefix.py backend/tests/test_curated_budget.py backend/tests/test_curated_flow_memo.py backend/tests/test_curated_flow_fanout.py", "exit": 0}
```

## Where I started and what the stack cost

Base `origin/land/final5` @ `34d5c55b4`; merged `lane/compose-walk-speed-1-pass2` @ `9de37df36`
(pass2 contains compose-walk-speed-1). Conflicts were only derived: `census_classes.py` (combined
land-train + compose_bench rows inside the 167-line budget), census import (HEAD's
`evidence.projection.census_classes`), pins/§6/STATE (taken HEAD then re-derived: census 97/89/39,
EXPECTED 174, reachable 312; parity suppression row for removed sibling import deleted; parity
re-read green at 1ad949854). `rederive.py` on the clean merged tree was green.

## Recon that paid, and what it cost

- A probe wrapper over the bench's frozen pool (`probe_walk.py`, workers=1) showed a settled
  compose is ~70-90 ms: pour ~14, build ~14, fill_last_page ~7, page_plan ~5, records ~5,
  accent ~4, furnish ~5, continuation ~3, more ~4. The cold profile's 35% fill_last_page was a
  first-encounter cost already amortised by `band_answer`; the residual cost is whole-page
  recomposition and Pydantic primitive construction.
- The first content-key probe found `body-block` missed 13,818 times because `_lines` passes a
  fresh default `TypeScale()` and `feature_body` passes a fresh `ItemFacts` cut-slice each
  compose; keying on content cut render misses 2939→1064 and hits 6186→8061 on one measured frame
  (workers=1 probe).
- The `part_ops` fast-copy draft skipped `PageFiller.__post_init__`, so desk `remaining` state was
  copied stale; the paired bench identity check caught it (page_plan bytes +48 KB on issue 5) and
  `4e3adec09` restricts the fast path to frozen, no-post-init dataclasses. Re-proved: edition_items
  sha b04f7af9 on all 5 issues, page_plan bytes identical on every issue, normalized diff only
  `/score/binding` on issues 2 and 5.
- Dead end at price ~25 min: per-page equality-slot caches for accent/furnish/align stored old
  pages and context keys that changed with the ledger; GC/memory cost ate the hit savings. Dropped
  it; kept the render-key and pour-prefix caches that proved cheap.
- Another dead end: whole-call snapshot-equality caches for contents/more/fill/page_plan compared
  full plans/pages on every call and cost more than the few hits saved. Dropped.
- Pour prefix cache: keying every item field by identity first hit 0; content/identity hybrid
  (`_value_key` with cached dataclass keys) gives 21 hits / 46 misses in the measured a4 issue;
  R10 stays safe because `fill_last_page` is not cached here.

## What I could not establish / where I waited

- Gate: paired `make bench` n=5 at load 7.2–9.5 gave base p50 4690 ms, tip 4700 ms (Δ +10 ms vs
  −450 ms gate). Family deltas: settle_pinned −110 ms, arrangements −118 ms, axes_trials +27,
  editorial +37. The gate is not met; reported honestly. Shared-laptop load moved p50 by >0.3 s
  between adjacent runs, so the p50 delta is noise-level, not a claim.
- C5 RSS poll at 50 ms can miss sub-50 ms peaks; widths 2/4/8 children peaked 297–302 MB with a
  428–469 MB parent; width 1 forks none.
- C3 probe paired `page_fingerprints` calls from the settle loop only; fill-ladder composes do not
  call it. 35 passes over 2 warm issues: 9 stable, 0 tails-only, 0 printed-equal-with-diff.
- Long waits: the settle test selection ran 2:26 under load; a workers=1 n=3 bench took 60 s
  under load 12.

## One deletion I believe in

`prefix_cache.py` (first block-item cache draft) was deleted: render memo already cached the
rendered parts and the extra item key cost roughly what it saved; `part_ops.py` kept the fast copy
that did pay, restricted after the `PageFiller` lesson.

## Three lines for the next lane

1. The remaining p50 is dominated by pour/build and Pydantic Primitive construction (write.py
   `parts_primitives` 28k calls/issue); an incremental pour keyed on section-prefix content or a
   cached `Item -> Primitive` conversion is the next real lever, not more per-stage memo.
2. `PageFiller` is a non-frozen dataclass whose live state is in `__post_init__`; any future fast
   copy must keep the post-init fallback (`flow/part_ops.py`).
3. `fill_last_page` cache was not attempted; band_answer already memoises form measurement, but the
   hole analysis (`page_holes`, `balance_last_spread`) still runs on every pass.

## Checks run at the final tree

- `make verify-changed BASE=34d5c55b4`: static green (verify-static-changed 128 files, doc checks
  passed), tests killed at the 4000 MB memguard cap at 321 s (exit 137, peak 4002 MB, 1440/7307
  done, 0 failing) — the same cap compose-walk hit; owning tests + static stand in.
- Owning tests at tip: `test_curated_flow_prefix.py`, `test_curated_budget.py`,
  `test_curated_flow_memo.py`, `test_curated_flow_fanout.py`, `test_curated_flow.py`,
  `test_curated_pour.py`, `test_curated_walk_{axis_repro,reuse,templates,critic}.py`,
  `test_page_accent.py`, `test_curated_head_carry.py`, `test_curated_settle_cost.py`: 88 passed,
  1 xfailed; plus `test_projection_census.py` 10 passed.
- `check_sizes --changed --base 34d5c55b4`: 128 changed, 0 over budget, 0 over ceiling (2 named
  debt on branch not ours: branch_layout, test_visibility_lake).
- `static_delta --base 34d5c55b4`: PASS (0 introduced ruff/format/pyrefly/sizes).
- seam: `harness.py check --fail-on-seam --base 34d5c55b4` → no seam touches, exit 0.
- `rederive.py` on the clean FINAL tree: census 97, EXPECTED 174, reachable 312, report
  unchanged/check green, 0 of 4 walls stale; sabotage 47/47 green (115.7 s), scenarios 49 green
  (4.9 s) re-read at 97e0a01f9; parameter-proofs/parity kept green at own shas.
- `tip-audit --require-tip`: 69/70, only red = `suite green at this tree` stale (suite receipt is
  the lander's; lane never runs land-suite/verify-fast/verify-full).
- `log-lint`: our log not among the 41 pre-existing tracked reds (same 41 at base); new log adds
  one passing enforced log.

## §10 Tools I did not use

- `make find` — not_used: the brief, scout study and review JSON named every file.
- `make explain` — not_used: no gate explanation needed; sizes/static were read directly.
- `make cost` — not_used: owning tests are small; verify-changed was the wide run.
- `make verdict` — not_used: the brief named the checks; no quick verdict asked.
- `make lanes` — not_used: single lane worktree; no shared ledger claims.

## Estimates (tagged)

- Bench gate missed (evidenced: paired `base-final2.json`/`tip-final2.json`).
- Identity holds (evidenced: bench hashes + canonical dump diff).
- Page-cache hit share ~47% of page calls on the phone frame (evidenced: probe memo counters).
- Incremental pour could save ≥150 ms/issue (unevidenced: not built).
