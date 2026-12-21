# test-tooling-speed-1 — work log

**Base:** 22e181814985cd221ecd18a78d770003bacc4e04 (origin/land/final5; rebased from 9a86fbee7 after PR #135 corpus and PR #136 base-reds fix landed) · **Branch:** lane/test-tooling-speed-1
**Scope:** reviewed tooling pilot hardening + own stacked PR integration (no docs/ADR/engine/perf bundle)

## LOG

```jsonl
{"t": "2026-12-21T04:51:43-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git rebase origin/land/final5 (af43ddb42)", "exit": 0, "why": "reviewed tooling changes replayed; derived pins re-derived after"}
{"t": null, "stamp": "none", "cmd": "pytest old stat-only reachable.py against new cache tests", "exit": 1, "why": "red-first: same-size mtime-restored edit and root collision failed (2 failed, 1 passed)"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_reachable.py new hardened fingerprint", "exit": 0, "why": "21 passed; content hash + root + full HEAD invalidates, temp dir cleaned"}
{"t": null, "stamp": "none", "cmd": "pytest focused size/rederive/primitive_duplication tests", "exit": 0, "why": "passed after hardening"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "derived pins/report refreshed on clean tip"}
{"t": null, "stamp": "none", "cmd": "git rebase origin/land/final5 (9a86fbee7) resolving derived conflicts to upstream; re-derive after", "exit": 0, "why": "perf-pictures #131 landed; reviewed tooling changes preserved, derived regenerated"}
{"t": null, "stamp": "none", "cmd": "matched ABBA base/tip on focused trio with load recorded", "exit": 0, "why": "all arms 39+21+33 passed; wall medians 339.0->217.2 s (-35.9%), user CPU -32/-37%, host load 7.4-16.25 (not quiet)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=9a86fbee7 (TDTOBS_VERIFY_CACHE=0)", "exit": 2, "why": "red: 795 passed, 2 failed pre-existing base-identical scripts_inventory reds (unregistered rederive_step + 216>215 ceiling); reproduced at base 9a86; no self-merge"}
{"t": null, "stamp": "none", "cmd": "git rebase --onto 22e181814 9a86fbee7 dropping derived/report/walls commits and re-deriving at the final tip", "exit": 0, "why": "mechanical reintegration after PR #136 fixed the base reds; reviewed product blobs preserved, worklog restored, derived/walls regenerated last"}
```

## Reframe and ambition

The reviewed tooling pilot took the repeated whole-tree scan out of the rederive and focused-test
path (pass-scoped judged cache, single-walk reachable edges, lazy size budgets/base counts). The
outcome is not "a faster script" but a developer who can disbelieve an edit while still thinking
about it and land it without wondering what a fast green omitted. The reviewed verdict was
"trustworthy with the stated gap": the design was accepted, but the cache could return a stale
state across a same-size mtime-restored edit or another root, the required lane worklog/report was
missing, and timing was contaminated. This integration closes those concrete gaps, rebases onto
current `origin/land/final5`, and keeps the pass cache pass-scoped (never a verdict cache).

## What changed (review followups closed)

1. **Pass-cache fingerprint hardening (`scripts/reachable.py`).** The key now hashes the resolved
   root path, the SHA-256 content of every walked file (not stats), the full HEAD commit, and the
   entry targets. Same-size edits with restored mtime, a different root with identical rel/size/
   mtime, or a commit get a new key; the cache still exists only when a pass sets
   `TDT_PASS_CACHE_DIR` and its directory is removed by `atexit`.
   - **TDD red→green:** against the previous stat-only fingerprint, the new tests failed 2/1 (same-
     size mtime-restored edit returned stale ORPHAN; root collision shared a key). With content/root/
     HEAD hashing the same tests pass (21 passed in `scripts/tests/test_reachable.py`, including
     explicit no-stale-state, root-key separation, and subprocess temp-directory-cleanup checks).
   - Cache remains pass-scoped, not verdict reuse: no file survives process exit and no fresh
     green is inferred from a cached verdict.
2. **Required lane worklog/report block added** at
   `evidence/worklogs/lanes/test-tooling-speed-1.md` (this file), tracked with LOG and §10 blocks.
3. **Size-budget accounting corrected.** The reviewed branch's rederive lowered two rows
   (`scripts/check_sizes.py` 431→429, `scripts/check_sizes_paths.py` 64→63) — tightening, never a
   weakening — and re-pinned `PINNED_WRITTEN_50` (after rebase onto 9a86fbee7 it is
   `0898ce4a...`, recomputed because perf-pictures' new ≥50 files, perf's earlier files, and this
   refactor's `scripts/check_sizes_write.py` crossing 50 lines join the written name set);
   recorded rows stay lowered, no ceiling/budget was raised.
4. **Matched timing measured with load recorded; no ≥30% claim from contaminated samples.** See
   "Matched timing" below (honest deltas/gaps; host load recorded per run).
5. **No test/proof deletion, no weakening, no runtime change.** `harness/tests/test_primitive_duplication.py`
   `raw_spawns` keeps the same counting rule in one AST walk (single binding pass, same
   `CompletedProcess`/alias exclusions); its suite passes, red-team controls are unchanged, and
   the focused owner suites pass. No cap/skip/timeout/coverage/assertion was weakened, and no
   harness/Fabric runtime was changed.

## Matched timing

Clean-tip matched ABBA (base = af43ddb42 clean worktree /private/tmp/wt-tts-af43, removed
after timing; tip = clean 2a7f0b753, the functional tip before rebase onto 9a86fbee7 and only
unmarked-comment/import-format cleanup after it; same pytest argv per arm: `uv run pytest -q <file>`; order base→tip→tip→base; each run
records `uptime` load before/after; host was **not quiet**: load 7.4–16.25 from concurrent lanes,
so wall deltas are provisional and no clean quiet-window ≥30% claim is made).

| file (passed) | base wall 1/2 s (load) | tip wall 1/2 s (load) | pair Δ | base/tip user CPU s |
|---|---|---|---|---|
| test_view.py (39) | 33.39 / 43.14 (9.65–16.25) | 17.90 / 22.12 (7.42–12.70) | −46.4% / −48.7% | 73.61,86.07 / 29.15,33.98 |
| test_land_train_derived_docs.py (21) | 106.98 / 126.21 (9.40–16.25) | 71.09 / 93.90 (7.97–15.34) | −33.5% / −25.6% | 93.49,99.36 / 58.26,77.80 |
| test_land_precheck.py (33) | 165.05 / 203.26 (7.77–13.29) | 102.00 / 127.43 (7.93–15.34) | −38.2% / −37.3% | 208.65,234.98 / 150.02,174.05 |

All 39+21+33 tests passed in every arm (no skip; earlier dirty-tip view skip was a tree-clean/
certificate guard, absent on the clean tip). Matched trio wall totals: base 305.4 / 372.6 s, tip
191.0 / 243.5 s; pair Δ −37.5% / −34.7% (medians 339.0→217.2 s, −35.9%), while total user CPU fell
375.8→237.4 s (−36.8%) and 420.4→285.8 s (−32.0%). Because load overlapped and was higher on the
second base arm, these are honest matched samples with recorded load, not a quiet-window proof and
not a guaranteed ≥30%; p50/p95 across only two samples per arm is reported as the two values above.
The earlier reviewed contaminated numbers (31.9% etc.) are not used as evidence.

## Report block

- **Reframe + Ambition:** stop paying for a whole-repository scan per tooling behavior while making
  the cache safe across content/root edits; the outside judge is a paired baseline/tip run with
  load recorded plus red→green invalidation tests and the fresh exact-tip lane gate.
- **TDD red→green commands/exits:** old stat-only fingerprint + new tests →
  `uv run pytest -q scripts/tests/test_reachable.py` failed 2 (same-size mtime-restored edit,
  root collision), 1 temp-cleanup passed; hardened fingerprint → 21 passed (exit 0). Focused
  size/rederive/owner suite → pass (exit 0).
- **Perf before/after or no change:** see matched timing table above; contaminated samples are
  not used to claim ≥30%.
- **Cleanup:** pass cache directory and temp files removed at child exit (asserted); no stray
  tracked scratch; baseline timing worktree removed; no test or proof deleted.
- **One friction:** derived pins conflict across rebased derived commits (`PINNED_WRITTEN_50` on
  each of four commits) → repeated manual conflict resolution cost minutes and risked a wrong pin;
  smallest fix: keep derived-only commits out of rebase conflict path and re-derive once at the
  final tip (what this lane did after replaying reviewed code commits).
- **Limits:** host load was not quiet during all measurements (concurrent lanes; load recorded per
  run); no production/CI full-suite telemetry; full private corpus not rerun here; caches remain
  pass-scoped only; wall certificate timing is host-local and provisional.
- **Gate blocker (reported, not merged):** fresh `TDTOBS_VERIFY_CACHE=0 make verify-changed
  BASE=9a86fbee7` on exact tip ca03ebd42 exited 2: 795 passed, 2 failed (0 skipped) in 730.2 s at
  load 14.96 with 59/950 test files selected; both failures reproduce identically on base
  9a86fbee7: `test_every_top_level_script_on_this_tree_is_registered` (unregistered
  `rederive_step`) and `test_the_top_level_count_holds_the_ceiling` (216 > 215). They are
  pre-existing base reds flagged in the prior review gap; this lane did not raise the ceiling or
  weaken/delete the tests, so the lane is pushed/reviewable but not self-merged.

Superseded: PR #136 fixed both base reds at `22e181814` (ceiling 215 unchanged, `rederive_step` moved to `harness/core/`,
PR #135 corpus list repaired). This branch is mechanically rebased onto that tip; the fresh
exact-tip `TDTOBS_VERIFY_CACHE=0 make verify-changed BASE=22e181814` receipt lives in the review
JSON/PR on the frozen final tip.

Rederive at `22e181814` kept the lowered budget rows (`scripts/check_sizes.py` 429,
`scripts/check_sizes_paths.py` 63) and re-pinned `PINNED_WRITTEN_50` to `2c2089c8...` (no raise).
Also repaired a base-owned parity wall red exposed by the refresh: `scripts/rederive_docs.py:31`
carried a bare `# pyrefly: ignore` from PR #136 (`9aa634375`); kept the public `_step` seam (tests
call `rederive_docs._step`) and restored the house `[missing-import]` pragma at 100 columns with one
space before the second `#` (no suppression row, budget, gate, ceiling or assertion change;
`test_static_argv_parity.py` and `test_rederive_docs.py` pass green on the same input that failed at
base `22e181814`).

## Honest limits

- The matched timing runs share this host with other lanes; each run records host load, and
  deltas are reported as measured rather than as a guaranteed ≥30% speedup.
- `verify-changed` is the per-change lane gate; full suite/private corpus acceptance was not
  rerun in this lane (unchanged obligation, not claimed).
- The pass cache still hashes the walked tree per cache lookup; correctness beats micro-cost and
  the win is avoiding the AST rebuild across the pass's children, not eliminating I/O.

## 10. Tools I did not use, and why

- make find — not_used (rg/git grep on known changed files)
- make explain — not_used (no gate failure outside focused owner tests)
- make cost — not_used (used directly timed pytest arms and recorded load)
- make verdict — not_used (own stacked PR; no merge verdict needed)
- make lanes CLAIM — not_used (single-lane worktree, no overlapping edits)
- make lane-start — not_used (ran scripts/evidence.py --lane-start directly for the LOG block)
