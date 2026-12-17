# STATE — lane curated-prune-axes-trials-pass2

**Lane:** `lane/curated-prune-axes-trials-pass2` · **Worktree:** `/tmp/wt-cpa2` · **Base:** `lane/curated-prune-axes-trials` @ `5fac4f9a7`
(close-out of `harness-local/agent-workflow/reviews/curated-prune-axes-trials.json`: 1 blocker + 2 followups).

**Done (committed):**
- **Blocker — evidence into the SHARED records dir** (untracked records, copied by hand from the lane
  worktree; not a git change): `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/curated-prune-2026-12-16/`
  now holds `axes_trials.json` (116 204 B, sha256 `cf3fa80e…`), `axes_trials.md` (3 808 B, sha256 `17f1b28a…`)
  and `probe_axes.py` (28 674 B, sha256 `494a1590…`, copied from `/tmp/cpa/`, NOT from the data dir —
  the brief's "wherever the lane wrote them"; it differs from the study's `probe_prune.py` in the
  documented 2 lines: `sys.path /tmp/wt-cpa/backend`, `PRUNE_OUT`).
- **Limitation line in `axes_trials.md`**: the page-identity proof is prose-only (51 rows, 27
  `edition_id`-derived leaves, 0 other diffs measured at the time; `compare.py` stdout not kept;
  `dailytea_cpa_before`/`_after` dropped) — not a re-count.
- **Prose precision (tracked):** `docs/composition-engine.md` findings equal modulo the
  `edition_id`-derived candidate `binding` hashes; `docs/decisions.md` per-frame `cover 1 and score
  up to 4; issue 1 also spends 2 on lead` + per-axis totals `cover 10, score 36, lead 4`; prior
  worklog + this `STATE.md` at `4.9 s` (the owner is `scripts/tip_stamps.json`: `scenarios.seconds 4.9`
  at `bf1886219`; commit `cfb3a133b`'s message still says 4.8 s, not rewritten).

**Checks at the final tree (base 5fac4f9a7, prose-only diff, 0 python files):**
- owning tests `test_curated_walk_axis_repro.py` + `test_curated_walk_reuse.py` + `test_curated_walk_templates.py`:
  6 passed in 0.41 s.
- `make verify-changed BASE=5fac4f9a7`: exit 0 in 8.6 s — plan says no test is attributable (no python
  changed), static stage green (doc sweeps green). The 255-file flow closure was not selected.
- `check_sizes.py --changed 5fac4f9a7`: green (vacuous — 0 python/svelte files).
- `static_delta.py --base 5fac4f9a7`: PASS, 0 introduced / 0 pre-existing.
- `harness.py check --fail-on-seam --base 5fac4f9a7`: exit 0, no seam touches.
- doc gates: `check_doc_citations`, `adr_index --check` (234/234), `harness_docs` (26 old paths, 14
  under cut), `vocab` (0 red) — all exit 0.
- `rederive.py` (at the final commit, clean tree): census 95 / EXPECTED 169 / reachable unchanged.
- `make tip-audit ARGS=--require-tip`: the 1 red is the lander's stale suite receipt; `land-suite`
  never run (brief).

**Next command:** none — report and stop. Lander resolves the 3-file trial-merge conflict
(`STATE.md`, `evidence/projection/census.json`, `scripts/tip_stamps.json`); no merge, no push here.

**Open question:** whether the ADR-40 `findings equal modulo candidate binding` claim should carry a
stored `page_identity` block beside the data — it cannot today (stdout lost, DBs dropped); the
limitation bullet says so.
