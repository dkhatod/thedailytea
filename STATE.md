# STATE — lane agent-docs-2-trim-pass3

**Status: complete on branch `lane/agent-docs-2-trim-pass3` (no merge, no push).**
Base: `origin/land/final5` @ `d07086b32` (merged onto `lane/agent-docs-2-trim-pass2` @
`92a714d56`); worktree `/tmp/wt-ad2p3`.
Brief: `harness-local/agent-workflow/briefs/agent-docs-2-trim-pass3.md`.
Review read: `harness-local/agent-workflow/reviews/agent-docs-2-trim-pass2.json` (0 blockers,
followups incl. the trial merge onto `d07086b32`).

## What pass 3 closed

### The 7 conflicts on `origin/land/final5` @ `d07086b32`
- **1 semantic:** the floor split the view rows out of `evidence/projection/census_classes.py`
  into `evidence/projection/census_classes_views.py` (+ `_different.py`, `_perf.py`). The
  lane's one-line string change moved to `census_classes_views.py:13`:
  `docs/concepts.md ledger` -> `scripts/concepts.json ledger`.
- **6 derived/train-owned** resolved `--ours` then re-derived: `docs/concepts.md`,
  `docs/projection-layer-design.md`, `evidence/projection/census.json`,
  `harness/report/report.{md,html}`, `scripts/tip_stamps.json`.

### Inherited floor reds (all confirmed red at `d07086b32` itself)
1. **3 read-cut reds from final5:** baseline pinned **101** with
   `docs/development-setup.md` 24,960 -> 25,220 B and `docs/testing-and-deployment.md`
   16,926 -> 17,417 B, and new `docs/harness/PERF.md` 12,310 B with no TL;DR. Added truthful
   `**TL;DR:**` signposts to all three (content kept), then `check_read_cut --write-baseline`
   shrank the baseline **83 -> 81** (lower only); `--check` green (81 pinned offenders of 117
   pages over 8,192 B in 353 in scope).
2. **`lint-imports` red at the floor:** stale `app.curated.fanout -> app.config` ignore rows
   referenced a module absent since the split, so import-linter exited 1 with `No matches for
   ignored import`. Removed the three rows and their stale comment; now **15 contracts kept,
   0 broken**.
3. **vulture @60 ratchet red at the floor:** 10 new findings and 6 stale baseline rows after
   final5 moved code. Whitelisted 9 proven false positives in `backend/vulture_whitelist.py`
   (FastAPI route handler, pydantic `@model_validator`/`@field_validator` methods, pydantic
   schema field, and five test/probe-facing functions) and deleted the unused
   `source_state.STATES` constant (the comment in `completeness.py` now names the six
   constants). Ratchet green: **453 current findings, 0 new, 6 removed** vs 459 baseline rows.
4. **Merged-tip hand quote:** `docs/projection-layer-design.md`'s wall-input line quote
   restored `654 -> 662` (merged `harness/selftest.toml` puts `tip_stamps.py` at line 662),
   caught by the owning projection/census tests.

### Heading allow rows + cosmetic why text
- `scripts/doc_heading_allows.toml`: ADR why text updated `199 -> 200` -> `203 at the merged
  tip`; 2 projection count rows added (page-orphans `88 -> 92`, different things `38 -> 42`
  as the census moved `96 -> 100`); 5 `STATE.md` headings and `backend/app/core/CONTEXT.md`'s
  trimmed heading recorded so the moved floor base is covered too.
- `check_doc_headings` green against default `origin/main` (1 decision), `--base 0ddc4e9c1`
  (33 decisions) and `--base d07086b32` (34 decisions).

### Evidence and walls
- `context_budget --write` + `context_map --write` refreshed: always-read **13,441 B**, 5
  budget violations by design (L3 23 of 92, T1/T2/T3); map 571 docs, 419 orphan, 167 ADR orphan,
  0 ADR index link.
- All four walls green on the merged tip's inputs: **sabotage 59/59 guards bit, scenarios 49
  cases** re-read at `9dbef2d3b`; **parameter proofs 17/17 proved, parity 76 passed** kept at
  `2b7c427de` where their input digests did not move; `rederive.py` reports every pin matches,
  **0 of 4 walls STALE**.

## Measured at the merged tip
| Item | Value |
|---|---:|
| census universe / page-orphans | 100 / 92 |
| `EXPECTED` scripts | 190 |
| reachable pins | live 338 · manual 9 · one-shot 1 · orphan 0 |
| `docs/concepts.md` (index) | 1,583 B |
| `scripts/concepts.json` (ledger) | 339,917 B |
| `docs/testing-visibility.md` | 90,483 B |
| read-cut offenders | 81 pinned (baseline shrunk 83 -> 81) |
| docs_dupes restatements | 76 |
| context budget | 5 violations by design: L3 23 of 92, always-read 13,441 B, T1/T2/T3 |

## Gates and receipts
- Gates green: `context_budget --check-evidence`, `docs_dupes --check`,
  `check_read_cut --check`, `context_map --check`, `concepts --check` + `--worktree`,
  `check_doc_citations`, `check_doc_headings` (default, `--base 0ddc4e9c1`, `--base
  d07086b32`), `vocab`, `adr_index --check` (236/236), `harness_docs`, `check_doc_freshness`,
  `lint-imports` (15 kept, 0 broken), `vulture_ratchet` (0 new).
- Owning 12-file tests: **167 passed in 83.43 s** (the 10 owning files plus
  `test_land_train_derived_docs.py` and `test_projection_census.py`, incl. the census guard).
- `verify-changed BASE=d07086b32`: static stage **green in 12.2 s** (all four static suites incl.
  vulture ratchet and doc sweeps); the suite stage **fell back to the whole suite** because
  `backend/vulture_whitelist.py` has no static importer, and memguard killed it (peak 2,426 MB,
  205 s sample, exit 2; total 822.2 s, run `20261218T012852-bf68579a29`). Per the brief's
  fallback: owning tests green + `static_delta --base d07086b32` **PASS** (0 introduced, 0
  pre-existing, 0 fixed).
- Sizes: `check_sizes.py --changed d07086b32` — **13 changed files, 0 over budget**, 1 over
  ceiling named debt (`evidence/projection/census.py` 778).
- Seam: `harness.py check --fail-on-seam --base d07086b32` passed — seam gate executed 4 checks
  for composition, curated and schema.
- `tip-audit --require-tip`: **81/82 checks pass**, sole red = the lander's stale suite receipt,
  **0 of 4 walls STALE**.
- `log-lint`: own log green (repo-wide lint reports pre-existing red logs in other lanes).
- Worklog: `evidence/worklogs/lanes/agent-docs-2-trim.md` (pass-3 section appended).
