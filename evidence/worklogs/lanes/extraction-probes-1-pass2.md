# extraction-probes-1-pass2 — work log

**Wall clock:** 2026-12-17T14:40:00-05:00 → 2026-12-17T15:55:00-05:00 (~75 min)   **Commands:** 24   **Guarded seconds:** unknown
**Tip at start:** 34aa4e13f   **Tip at end:** see `git log -1`   **Files touched:** 9 + worklog

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/extraction-probes-1-pass2 /tmp/wt-ep1p2 lane/extraction-probes-1", "exit": 0, "why": "worktree from reviewed lane"}
{"t": null, "stamp": "none", "cmd": "git merge --no-ff origin/land/final5", "exit": 1, "why": "10 conflicts (STATE, concepts, projection doc, census, report x2, reachable_pins, size_budgets, test_check_sizes_write_tree, tip_stamps) — resolved STATE --ours, the rest --theirs"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_fetch_budget.py::test_the_burst_and_rate_politeness_constants_stay_put -q (HOST_BURST 8->16, HOST_RATE_PER_S 32.0->64.0)", "exit": 1, "why": "red-first for the new guard: both mutations failed before the assertions existed; 5 passed after"}
{"t": null, "stamp": "none", "cmd": "uv run python .../yt_app_probe.py", "exit": 0, "why": "live re-run: per-video is_short map identical 15/15 across conc8/conc16; saved yt_app_probe.json keeps the original timings plus the map"}
{"t": null, "stamp": "none", "cmd": "uv run python .../substack_probe2.py", "exit": 0, "why": "re-run with slug lists stored: page2/before 200 count 25, 25/25 slug overlap on switchedonpop and blackbirdspyplane"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write <50 touched code paths>", "exit": 0, "why": "filtered: 14 lowered, 28 added, 247 sub-50 rows kept; both >=50 pins moved"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_sizes_write_tree.py -q", "exit": 0, "why": "1 passed after the pins moved (was 1 failed)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census, concepts, projection quotes, reachable re-derived; report/stamps skipped on the dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed (was 1 failed at 34aa4e13f)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 1, "why": "merge defect: doc cited explain_provenance.py:569 after pass 1 split the rows into JSON; sabotage baseline red — fixed to explain_provenance_rows.json:903"}
{"t": null, "stamp": "none", "cmd": "make sabotage (via rederive walls refresh)", "exit": 0, "why": "47/47 BITE green after the citation fix (was 46/47 1 BASELINE RED doc-citation-symbol)"}
```

## 1. Where I started, and why there
The review of `lane/extraction-probes-1` @ `34aa4e13f` passed the adoption and the 12 rejections
but blocked the stale census: pass 1's worklog line 144 names `test_explain_targets.py`, the
explain consumer grep matches it, so explain records 13→14, total 86→87, sum 312→313, and
`evidence/projection/census.json` + `docs/projection-layer-design.md` §6 were committed before
that worklog line existed. `rederive.py` exited 0 while rewriting census.json dirty, which hid the
drift. I read the review JSON, the brief, the pass-1 worklog, study, ledger and the data dir, then
created a worktree from the reviewed branch and merged `origin/land/final5` @ `0ddc4e9c1`.

## 2. The recon that paid, and the recon that did not
- Paid: `git diff origin/land/final5..HEAD` gave the 50 touched code files for the filtered
  `check_sizes --write`; a scratch dry-run first showed the delta was exactly 14 lowered ≥50 rows
  and 247 sub-50 rows (a bare whole-tree `--write` would have dropped them, plus 344 unrelated
  unrecorded rows).
- Paid: the consumer grep is `git grep -l -E` over **tracked** files (census.py `consumers()`), so
  every tracked worklog/STATE naming `explain_targets` shifts the count; the final rederive must
  come after the final worklog/STATE commit.
- Did not pay: nothing significant; the probe re-runs cost ~20 s and ~5 s of live network.

## 3. Decisions, and what decided them
- **Resolve conflicts to final5 and re-derive, STATE --ours.** The 9 derived/docs/pins files are
  all writers' output on final5; `STATE.md` is lane-private (STANDARD-CHANGELOG-2026-12-14 rule 20).
- **Re-run the probes rather than reword.** The two live probes are cheap: re-running stores the
  per-video `is_short` map and the returned Substack slug lists instead of weakening the claims.
- **Cite saved data for the two unsupported numbers.** `srcset_probe3.json` rows replace the unsaved
  theankler dimensions; selectolax rejection rests on the recorded article_blocks p50 22.8 ms plus
  the off-loop parse (`fullstory.py:315` uses `asyncio.to_thread`) — no wall delta is claimed.
- **Guard the politeness constants.** Add one assertion test to `test_fetch_budget.py`; reversal
  is one test.

## 4. Dead ends, with their price
- A bare `check_sizes --write` was rejected on inspection: its dry run changes 261 rows (247 of
  them sub-50 rows that rule 4 says carry no budget). Filtered to the 50 touched paths instead;
  42 rows changed, 0 removed.
- Re-running `yt_app_probe.py` overwrote the original timing JSON (different origin latency);
  restored the original 6 timing rows and kept the re-run under `rerun` with the map at top level.

## 5. What I could not find
- No way to make the explain consumer count stable against prose mentions of test file names: any
  tracked worklog naming `test_explain_targets.py` is a consumer by `git grep -l`. The census is
  re-derived after the final commit instead; the transient drift mechanism is the lesson.

## 6. Where I waited
Live YouTube 15-HEAD waves (two concurrency runs × 3) ~16 s; Substack archive probe ~5 s. Nothing
else ≥ 30 s besides the 4-file pytest set (~85 s).

## 7. What I would delete, and what I would keep
- **Delete:** nothing in the tree; the stale sub-50 rows in `size_budgets.json` are a known rule-4
  leftover, deliberately left untouched.
- **Keep:** the filtered `check_sizes --write <paths>` habit and the rederive-at-final-commit
  ordering.

## 8. What I would tell the next lane, in three lines
1. Commit every tracked doc/worklog/STATE before the final `rederive.py`; the census greps tracked
   files with `git grep -l`.
2. `rederive.py` exiting 0 while rewriting a pin is drift, not green — commit the pin and run it
   again until it says unchanged.
3. Never run a bare `check_sizes --write` on a merged tree; filter to your touched code paths.

## 9. Honest numbers
- Census drift closed at the final commit: `test_projection_census.py` 10 passed (was 1 failed,
  9 passed) — evidenced (command output).
- Burst/rate mutation guard: 2 mutations red, 5 passed after — evidenced.
- `yt_app_probe.json` per-video map 15/15 identical across 6 runs — evidenced (saved JSON);
  re-run timings differ by origin latency only, unevidenced as a speed claim.

## 10. Tools I did not use, and why

- `make find` — not_needed: the review named the files and values.
- `make explain` — not_used: no gate red needed a reading.
- `make cost` — not_used: no suite or compose ran; scoped tests only.
- `make verdict` — not_used: base is `origin/land/final5`, not a merge gate.
- `make lanes` — not_used: the lane worked in its own worktree.

## Final checks at the final commit (tree clean)
- **Blocker proof:** `uv run pytest scripts/tests/test_projection_census.py -q` → **10 passed** at the
  final commit (was 1 failed, 9 passed at 34aa4e13f). The cited 4-file set
  (`test_projection_census.py` + `test_view.py` + `test_check_sizes_write_tree.py` +
  `test_census_classes.py`) → **46 passed, 1 skipped** (skip = the clean 70/70 tip-audit baseline,
  which a lane cannot reach while the lander's suite receipt is red).
- **Census re-derived at the final commit:** census 97 universe, consumers explain 92 (43 code + 12
  docs + 21 tests + 16 records), selftest 88, tip-audit 101, scorecard 45, sum 326; projection doc
  §6 + `scripts/view.py` re-quoted; EXPECTED 177 unchanged; reachable live 310.
- **Owning tests:** `backend/tests/test_fetch_budget.py` + `test_youtube_channel_cache.py` +
  `test_picture_header_reads.py` + `test_ingest_accounting.py` + `test_plugin_youtube.py` →
  **55 passed**. New guard red-first: `HOST_BURST = 8→16` and `HOST_RATE_PER_S = 32.0→64.0` each
  failed the new test before it existed; 5 passed after.
- **verify-changed:** `make verify-changed BASE=0ddc4e9c1` refuses to scope (the merged plugin load
  sites are opened by path → whole-suite fallback; never verify-fast/full in a lane). Pass2-scoped
  `scripts/verify_changed.py --base 69c0c6bb6` (the final5 merge commit): **green** — 4 test files,
  50 passed, 0 failed, 1 skipped · static 12.1 s + tests 145.1 s = 159.8 s.
- **Static:** `make verify-static-changed BASE=0ddc4e9c1` green for 51 files (0 over budget, 1 over
  ceiling = recorded debt `plugins/youtube/youtube/__init__.py`); `make verify-static-delta
  BASE=0ddc4e9c1` PASS (0 introduced, 0 pre-existing, 0 fixed).
- **Seam:** `harness.py check --fail-on-seam --base 0ddc4e9c1` passed (3 seam checks: plugins,
  schema).
- **Sizes:** `check_sizes.py --write` filtered to the 50 touched code paths → 14 lowered, 28 added,
  0 removed, the 247 sub-50 rows kept; both ≥50 pins moved; `test_check_sizes_write_tree.py` green.
- **rederive at the final commit:** every pin unchanged — census, concepts, projection quotes,
  EXPECTED 177, reachable live 310, report page `--check` green, **0 of 4 walls to re-read**, exit 0.
- **tip-audit `--require-tip`:** **69/70 pass, 0 of 4 walls STALE**, tree clean, all 4 walls green
  reads (sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76); the one red is the
  lander's suite receipt (`make land-suite`, never run in a lane).
- **log-lint:** `extraction-probes-1-pass2.md` green; `make log-lint` exits 2 only for the
  pre-existing red logs of other lanes (41 tracked).
- **One merge defect fixed on the way:** the projection doc cited `explain_provenance.py:569` after
  pass 1 split the provenance rows into `explain_provenance_rows.json` (78-line module), making
  `check_doc_citations.py` red and sabotage 46/47 with 1 BASELINE RED; re-pointed to
  `scripts/explain_provenance_rows.json:903` (sabotage 47/47 BITE). The gitignored shared
  `round5-source.json` was also copied from the main checkout's `scratch/anilist-art/` to the
  worktree's `evidence/anilist-art/` so `test_scenarios.py` passes locally (pre-existing path gap;
  untracked, not in the branch).
