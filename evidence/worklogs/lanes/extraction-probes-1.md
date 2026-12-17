# extraction-probes-1 — work log

**Wall clock:** 2026-12-17T12:20:00-05:00 → 2026-12-17T13:15:00-05:00 (~55 min)   **Commands:** 42   **Guarded seconds:** unknown
**Tip at start:** 34d5c55b4 (+ merge 0b368a6c6 → dd7302382)   **Tip at end:** (final commit)   **Files touched:** 7 + worklog

## LOG

```jsonl
{"t": "2026-12-17T13:06:40-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cat harness-local/agent-workflow/briefs/extraction-probes-1.md", "exit": 0, "why": "read brief"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/extraction-probes-1 /tmp/wt-ep1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": "2026-12-17T12:34:09-05:00", "stamp": "observed", "cmd": "git merge --no-ff lane/refresh-decisions-1", "exit": 0, "why": "stack merge; conflicts resolved --ours to base then re-derived"}
{"t": "2026-12-17T12:35:44-05:00", "stamp": "observed", "cmd": "git commit -q -m 'wip(lane): state + merge refresh-decisions-1; probe plan'", "exit": 0, "why": "early WIP commit"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/yt_probe.py", "exit": 0, "why": "YouTube bytes/req/wall (oEmbed 200/868 B, feed 17 878 B, shorts c4 4 180 ms, c8 2 650–3 190 ms, c16 1 607 ms)"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/yt_probe2.py yt_probe3.py", "exit": 0, "why": "InnerTube resolve_url 1 170 B/55 ms; mobile page 2.2 MB; feed alone 36 ms"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/collect_corpus.py", "exit": 0, "why": "55 live pool story pages saved"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/corpus_probe.py", "exit": 0, "why": "JSON-LD fallback: 0/55 pages with articleBody, 0/55 trafilatura-empty"}
{"t": null, "stamp": "none", "cmd": "/tmp/probe-venv/bin/python .../extraction-probes-1/extractor_probe.py", "exit": 0, "why": "readability F1 0.685 @13.8 ms; newspaper 0.798 @190.7 ms; selectolax parse -86 %"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/substack_probe.py substack_probe2.py substack_probe3.py", "exit": 0, "why": "archive/posts/truncation: no truncated free posts, no archive pagination"}
{"t": null, "stamp": "none", "cmd": "/tmp/probe-venv/bin/python .../extraction-probes-1/gnews_probe.py", "exit": 0, "why": "googlenewsdecoder 19/20 resolve, 40 req, 7 128 ms vs 0 today"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/wp_probe.py wp_probe2.py", "exit": 0, "why": "WP REST 2/16 hosts; 1 req 954 ms vs 10 req 485 ms"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/wayback_probe.py", "exit": 0, "why": "Wayback 7/12 snapshots, 0 bodies gained, 300–4 809 ms"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/srcset_probe.py srcset_probe2.py", "exit": 0, "why": "srcset in feeds; velvet plan 215→28 reads but 3/24 bigger-form loss"}
{"t": null, "stamp": "none", "cmd": "/tmp/probe-venv/bin/python .../extraction-probes-1/ort_batch_probe.py ort_batch_probe2.py", "exit": 0, "why": "batch1 fixed shape; dynamic copy 807.7 vs 517.5 ms and masks not equal"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/libvips_probe.py", "exit": 0, "why": "Pillow decode+measure 329.7 ms/8; libvips absent; stage 2.2 %"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/budget_probe.py", "exit": 0, "why": "HostBudget 15×1 s requests: c8 2 004 ms, c16 1 223 ms"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_youtube_channel_cache.py backend/tests/test_fetch_budget.py -q", "exit": 1, "why": "RED: both strengthened tests fail at concurrency 8"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_youtube_channel_cache.py backend/tests/test_fetch_budget.py -q", "exit": 0, "why": "GREEN at 16 (6 passed)"}
{"t": "2026-12-17T13:05:59-05:00", "stamp": "observed", "cmd": "git commit -q -m 'perf(youtube): 15 Shorts HEADs in one wave …'", "exit": 0, "why": "commit adoption"}
{"t": null, "stamp": "none", "cmd": "uv run python .../extraction-probes-1/yt_app_probe.py", "exit": 0, "why": "app-path p50 3 570 → 2 161 ms at 16, is_short identical"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 2, "why": "refused to scope: merged plugin load sites opened by path -> whole-suite fallback, skipped per the standard (never verify-fast in a lane)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base dd7302382 --plan", "exit": 0, "why": "107 test files attributable to the merge-commit diff (run below)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=34d5c55b4", "exit": 0, "why": "green 46 files; check_sizes 0 over budget"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=34d5c55b4", "exit": 0, "why": "static_delta PASS 0 introduced"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "seam gate passed (plugins, schema checks executed)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches the final tree; walls re-read (sabotage 46/47 1 baseline red, parameter-proofs 17/17 green, scenarios 49, parity 76)"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "69/70 pass, 0 of 4 walls STALE; only red is the suite receipt (evidence/suite_green.json at 99eede796287) — land-suite is the lander's, never run in a lane"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 2, "why": "extraction-probes-1.md green after the §10 block; command exit 2 only for other lanes' pre-existing red logs"}
```

## 1. Where I started, and why there
Read the brief, `docs/harness/HEAD.md`, the two scout studies (§4–§6, §5–§6, §8, §11), the library ledger
and the plugins named in the brief. Created the worktree from `origin/land/final5` (34d5c55b4), merged
`lane/refresh-decisions-1` @ `0b368a6c6` as the brief instructs. Conflicts were all derived files
(`census.json`, `census_classes.py`, `view.py`, `rederive.py`, `tip_stamps.json`, projection doc,
`STATE.md`): resolved `--ours` to base per `HOWTO-change` / land-train practice and re-derived at the
final commit. Premise check: the brief's "channel-id from feed" is not a real path — the handle→feed
URL needs the channel id, and `?handle=`/`?user=` answer 400/404; the real merged win is the
`ctx.state` cache (already in the stack) plus the Shorts fan-out.

## 2. The recon that paid, and the recon that did not
- **Paid:** live YouTube probe (bytes + wall per path) → showed the channel page is 2.2 MB decoded
  (0.5–0.7 s, cached once) and the real floor is 15 Shorts HEADs; c8 vs c16 halved it. Saved 55 pool
  story pages into a fixed corpus → every extraction/srcset question answered on the same input in
  seconds. Substack probe → proved free bodies are not truncated and archive has no pagination.
  `srcset_probe2.py` planned-read arithmetic → found velvet's 187 form probes, then `srcset_probe3.py`
  sampled 24 URLs and found 3/24 genuinely larger at w_1600 (the reason to reject trusting srcset).
- **Did not pay:** `find /` for ONNX models (slow; the model ships at `backend/app/core/models/`);
  an early `yt_probe3.py` run from `/tmp` (a stray `/tmp/struct.py` shadowed stdlib `struct`);
  the first `substack_probe.py` run (httpx 0.28 `r.url.netloc` is bytes — built an invalid archive
  URL for all six feeds until `r.url.host` was used).

## 3. Decisions, and what decided them
- **Adopt YouTube/fetch concurrency 16** — app-path p50 3 570 → 2 161 ms (−39.5 %), same is_short
  15/15, burst 8/rate 32 unchanged; red-first tests failed at 8 → green at 16. Cost to reverse: two
  constants + two tests + 3 doc lines.
- **Reject every other candidate** — each measured against the §7 minimum delta on the pool/corpus;
  numbers in the study and the ledger. Cost to reverse: probe scripts remain in the records dir.
- **Merge the stack** after the probe design, not before, so the baseline included `refresh-10x-1`'s
  cache/budget and the only delta measured here is the concurrency.
- **Update ADR-0091 amendment 03's numbers** (8→16) rather than leave a contradiction: the ADR's
  own "rows to tune" clause says these are tunable; flagged for gated review in the report.

## 4. Dead ends, with their price
- **InnerTube handle lookup** (1170 B/55 ms): works, but needs a hardcoded public web key and an
  undocumented endpoint; the page lookup is cached once per handle so the gain is cold-only. Price:
  ~4 commands; rejected on risk, not speed.
- **JSON-LD articleBody**: expected a fallback for trafilatura-empty pages; the 55-page corpus had
  0 such pages and 0 JSON-LD bodies. 1 script, done in seconds once the corpus existed.
- **srcset at ingest**: expected to remove velvet's 187 reads; the feed's stated ladder stops at
  1456 px while the CDN honours w_1600 on large originals (3/24). Would trade facts for speed.
- **ORT batching**: shipped u2netp is fixed batch 1; an `onnx` dim rewrite made batch 8 **56 %
  slower** and non-identical masks (1.34e-5 noise crossing the 0.5 threshold). Price: ~10 min.
- **First app-path probe** used the plugin fetch directly on a channel link (no cache test); the
  cache is covered by the merged test.

## 5. What I could not find
- A server-stated way to map `@handle`/video→channel id in the Atom feed (400/404 on
  `?handle=`/`?user=`/`?v=`); no public feed accepts a handle.
- Any pagination on Substack's archive (`page`/`before` ignored; `offset`/`cursor`/`limit>25` 400).
- libvips on this machine (no system library; `pyvips` cannot load `libvips.42.dylib`), so libvips
  is rejected on the stage-share clause (2.2 % < 5 %) rather than a measured speedup.
- A dynamic-batch u2netp export (only a protobuf dim rewrite; ORT warned on output shapes).

## 6. Where I waited
- Live probes on YouTube's 15 HEADs (2–4 s each run × 6 runs) and Wayback availability (up to
  4.8 s per query on 12 candidates). Nothing else waited; corpus and pictures probes ran on local
  files or one request each.

## 7. What I would delete, and what I would keep
- **Delete:** none of the probe scripts (raw data for the ledger); the test-only
  `u2netp_dynamic.onnx` is in the shared records dir, not the tree.
- **Keep:** `HOST_CONCURRENCY = 16` / `SHORTS_CONCURRENCY = 16` with the one-wave comment and the
  strengthened concurrency tests. The corpus under `records/studies/data/extraction-probes-1/corpus/`
  is a reusable fixed input for any future extractor/srcset probe.
- **Worth a follow-up (not done here):** platformer.news is a Substack-custom-domain source whose
  links are root slugs (no `/p/`) and whose archive is 404; its feed has 0-word entries. Recorded in
  the study limits.

## 8. What I would tell the next lane, in three lines
1. The sources are already fast where the stack touched them; the remaining grab time is the per-request
   origin floor (YouTube Shorts HEADs ~1 s each), not our parsing — do not add libraries for parse ms.
2. The 55-page corpus and the 8 parity pictures in the shared records dir are ready for any §6/§7
   probe; use them before installing anything (readability/newspaper/selectolax all failed their gates).
3. `HOST_CONCURRENCY` is now 16 (burst 8, 32 req/s) — anything relying on the old 8 cap in docs/tests
   was updated here; the ADR row change is gated and needs the manager's review.

## 9. What I changed in the stack merge (not a probe)
- Resolved the derived-file conflicts (`census*`, `view.py`, `rederive.py`, `tip_stamps.json`,
  projection doc, `STATE.md`) to `origin/land/final5` and re-derived at the final commit.
- `scripts/explain_provenance.py` hit its 700-line budget as a merge sum (base `land-train` row +
  stack `grab-probe` row = 701): the table (data, per the module's own docstring) moved to
  `scripts/explain_provenance_rows.json`; `PROVENANCE` loads it with the same dataclass;
  `sabotage_catalogue_gates.py`'s `card-currency` guard follows the rows to the JSON.
- Payed down the stack's 5 `# type: ignore` (budget 385 → 380 == frozen 380) and dropped the stale
  `census.py` `missing-import` suppression row; projection doc §1/§2/§3/§6 re-quoted at the merged
  census (97 universe / 89 orphans, 23/27/39, 34+55; explain map 19 885 B; consumers
  86+87+94+45=312; wall inputs 37/62/111/40); `size_budgets.json` re-recorded with `--write`
  (14 lowered, 366 new ≥50 rows from the stack) and the `>=50` pins moved; `scripts/view.py`'s
  map baseline 19 861 → 19 885 B.

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named the files and plugins; I read them directly.
- `make explain` — `not_used`: no gate red needed a reading; `HOWTO-tooling` covered the commands.
- `make cost` — `not_used`: no suite or heavy compose ran; only scoped tests and live probes.
- `make verdict` — `not_used`: base is `origin/land/final5`, not a merge gate; `make reds` was not run.
- `make lanes` — `not_used`: the lane worked in its own worktree on files the brief assigned.

## Final checks at the final commit (tree clean)
- Owning tests: `backend/tests/test_youtube_channel_cache.py` + `test_fetch_budget.py` (red at 8 →
  green at 16, 6 passed), `test_plugin_youtube.py`, `test_picture_header_reads.py`,
  `test_ingest_accounting.py`, `test_telemetry_source.py` (fixed the stack's stale mock: 52→pass),
  `scripts/tests/test_explain_provenance.py` (11), `test_explain_targets.py` + `test_toolbelt_card.py`
  (16), `test_projection_census.py` + `test_view.py` + `test_check_sizes_write_tree.py` +
  `test_census_classes.py` (46 passed, 1 skipped clean-worktree baseline), parity trio (76).
- `make verify-changed BASE=34d5c55b4`: **refused to scope** — the merged stack's plugin load sites
  (`plugins/rss`, `plugins/substack`, `plugins/youtube`) are opened by path, so it names no test and
  falls back to the whole suite; skipped per the standard (never verify-fast/full in a lane).
  Scoped form `verify_changed.py --base dd7302382` (the merge commit; my diff): 117 test files,
  **924 passed, 1 failed** — `scripts/edition_reel/tests/test_scenarios.py::test_binge_scenario_has_twelve_real_study_episodes`,
  pre-existing environment gap: it needs the gitignored
  `harness-local/agent-workflow/evidence/anilist-art/round5-source.json`, absent in the main
  checkout too (not my diff; `FileNotFoundError`).
- `make verify-static-changed BASE=34d5c55b4`: green 51 files, `check_sizes --changed` 0 over budget;
  `make verify-static-delta BASE=34d5c55b4`: PASS (0 introduced, 0 pre-existing, 0 fixed).
- Seam: `harness.py check --fail-on-seam --base 34d5c55b4`: passed, 3 seam checks executed
  (plugins, schema).
- `scripts/rederive.py`: every pin matches the final tree (census 97 universe, EXPECTED 173,
  reachable live 306, report green, wall stamps recorded at the final tree).
- `make tip-audit ARGS=--require-tip`: **69/70 pass, 0 of 4 walls STALE**; the one red is the
  suite receipt (`evidence/suite_green.json`, read at 99eede796287) — `make land-suite` is the
  lander's and never run in a lane.
- `make log-lint`: `extraction-probes-1.md` green after the §10 block; command exits 2 only for
  the 36 pre-existing red logs of other lanes.
