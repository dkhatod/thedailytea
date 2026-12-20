# ADR-0199: `verify-changed` reuses only an exact lake green

- **Status:** accepted
- **Date:** 2026-12-20
- **Deciders:** owner, manager
- **Related:** `docs/testing-visibility.md`, `docs/harness/HEAD.md`, `harness/harness.toml` `[doc_triggers]`

## Context

`verify-changed` re-runs the selected python tests for a diff even when the lake already records
a green result for every selected nodeid at the same clean HEAD sha and environment fingerprint.
Reusing a stale row would be worse than paying for the run, while re-running identical evidence is
the most common repeated cost in the lake. The visibility doc is a gated `docs/` trigger, so the
behaviour contract needs one accepted decision record rather than a status note.

## Decision

`verify-changed` may skip its selected python `make tests` child only when the lake holds a green
run at the clean HEAD sha and the exact six-field environment fingerprint
(`python_version`, `pillow_version`, `platform`, `corpus_present`, `model_files_present`,
`parameters`), and every nodeid currently collected for every selected file has a passing row in a
green run at that key and no failing or skipped row at that key. The rule is all-or-nothing per
stage: one uncached, new, red or skipped nodeid means the whole selection reruns, and no partial
nodeid count is reported.

Every miss prints its exact reason — dirty worktree, missing lake, collection failure, cached
red or skipped nodeid, new or uncached nodeid, sha or env mismatch, or `TDTOBS_VERIFY_CACHE=0`
opt-out — and reruns the child with its original exit code. A cache or lake failure is best-effort
and never changes the gate's exit code. A hit records its selection row and prints
`measured: 0 tests`; it adds no new test evidence.

## Consequences

### Positive

- Repeated selections with identical clean sha, env and collected nodeids skip the child and say
  why in the receipt.
- Reuse never hides a red, skip, env drift, dirty tree, missing nodeid or missing lake: each is a
  printed miss and a measured rerun.

### Negative

- Collection still costs one `pytest --collect-only` per candidate hit; a full selected nodeid
  manifest in the lake would remove that cost later.
- The fingerprint cannot see ignored-file content or dependency versions outside the six probed
  fields; such drift can reuse a green at the same sha and probed env.

### Neutral

- No lake schema change: the decision reads existing `runs`, `git_snapshots`, `env_snapshots`
  and `test_results` rows.

## Alternatives considered

- **Bare sha reuse:** rejected — a dirty tree and a changed environment fingerprint can change
  test outcomes at the same recorded sha.
- **Partial file reuse:** rejected — a mixed hit/miss selection would report a measured result
  smaller than the selection and make the receipt harder to trust.
- **Silent fallback on miss:** rejected — the lane and reader cannot tell cache reuse from a
  failed reuse without the exact reason on stdout.

## References

- `docs/testing-visibility.md` — the reader-facing command and receipt contract.
- `scripts/verify_changed.py` — `_cache_hit` and the selected stage receipt.
- `harness/bin/tdt_test_visibility/run_cache.py` — the lake lookup, fingerprint and miss reasons.
- `harness/tests/test_visibility_run_cache.py` — unit, miss-reason and end-to-end observation
  tests.
- `scripts/tests/test_verify_changed_cache.py` — gate wiring, opt-out and reason-printing tests.
