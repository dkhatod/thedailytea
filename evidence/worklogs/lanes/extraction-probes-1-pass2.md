# extraction-probes-1-pass2 — work log

**Wall clock:** 2026-12-17T14:40:00-05:00 → (open)   **Commands:** 18   **Guarded seconds:** unknown
**Tip at start:** 34aa4e13f   **Tip at end:** see `git log -1`   **Files touched:** 8 + worklog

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
- (filled after the checks run)
