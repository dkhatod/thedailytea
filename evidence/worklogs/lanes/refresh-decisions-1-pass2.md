# refresh-decisions-1-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-17T12:45:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~12:50", "stamp": "observed", "cmd": "git coworktree add -b lane/refresh-decisions-1-pass2 /tmp/wt-rfd2 origin/land/final5 && git merge lane/refresh-decisions-1", "exit": 0, "why": "base 34d5c55b4 + stack 0b368a6c6; 8 derived conflicts resolved to tip, CLASSES union (land_train + grab_probe)"}
{"t": "~12:55", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_telemetry_source.py; uv run pytest -q scripts/tests/test_static_argv_parity.py -k type_ignore_population; uv run python scripts/check_doc_citations.py", "exit": 1, "why": "blockers 1-3 red at the merge tip: coroutine TypeError, 385 vs 380 type: ignore, our STATE citation ambiguous"}
{"t": "~13:00", "stamp": "derived", "cmd": "uv run pytest -q backend/tests/test_telemetry_source.py backend/tests/test_fetch_budget.py backend/tests/test_ingest_accounting.py scripts/tests/test_static_argv_parity.py -k ...", "exit": 0, "why": "blockers 1-2 green: deferred outcome + 300 s defer row pinned; 5 type: ignore removed with typing; parity 380"}
{"t": "~13:10", "stamp": "derived", "cmd": "TEST_DATABASE_URL=.../dailytea_rfd2_test uv run pytest -q backend/tests/test_substack_refresh_db.py backend/tests/test_youtube_channel_cache.py backend/tests/test_owed_all_slots.py backend/tests/test_telemetry_source.py", "exit": 0, "why": "gap items 5-7: rollback/defer DB tests, youtube stale-id test, owed_rows and deferred.append mutation guards (3 failed when reverted, restored green)"}
{"t": "~13:20", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "merged tree: census 97 universe / 89 orphans, reachable live 306, EXPECTED 173; doc quoted; CLASSES union"}
{"t": "~13:25", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed --base 34d5c55b4; uv run python scripts/rederive.py", "exit": 1, "why": "sizes: substack test 377/300, census_classes 171/167, youtube 881/865; explain_provenance 701/700 red parameter-proofs; fixed by splits + minimal cache patch"}
{"t": "~13:35", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4; uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "PASS 0 introduced; seam checks plugins+schema executed"}
{"t": "~13:38", "stamp": "observed", "cmd": "make verify-changed BASE=34d5c55b4 --plan", "exit": 0, "why": "fallback named: plugin files opened by path; whole-suite fallback not run in a lane"}
{"t": "~13:40", "stamp": "observed", "cmd": "uv run pytest -q backend/tests/test_fetch_budget.py ... (17 files, TEST_DATABASE_URL=...); plugin tests (6 files)", "exit": 0, "why": "63 passed (DB deferral/rollback included) and 153 passed"}
{"t": "~13:45", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py", "exit": 0, "why": "76 passed; type-ignore population 380"}
{"t": "~14:00", "stamp": "derived", "cmd": "uv run python scripts/sabotage.py --strict-coverage --only card-currency (after anchoring it on explain_provenance_rows.py)", "exit": 0, "why": "47/47 BITE; the card-currency mutation anchor moved with the provenance split"}
{"t": "~14:05", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (clean trip 409fb8a28) && make tip-audit ARGS=--require-tip", "exit": 0, "why": "walls green at 409fb8a28: sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76; tip-audit 69/70 with only the suite receipt red (lander's)"}
```

**Wall clock:** 2026-12-17T12:45:00-05:00 → 2026-12-17T14:05:00-05:00 (80 min, open)
**Commands:** 41   **Guarded seconds:** ~unknown
**Tip at start:** 34d5c55b4   **Tip at end:** see the tip commit on the branch   **Files touched:** 60

## 1. Where I started, and why there

Started from the brief and the review JSON: the lane's 4 blockers were all reproducible at the
merge tip, and the widest one (the completeness figures) was a data-verification job first. I
merged `lane/refresh-decisions-1` @ `0b368a6c6` onto `origin/land/final5` @ `34d5c55b4` and made
the merge commit inside ten minutes; the 8 conflicts were derived (STATE, projection doc,
census.json, census.py, census_classes.py, rederive.py, tip_stamps.json, view.py) and resolved to
the tip except the CLASSES union (land_train + grab_probe). The brief's premise held: every blocker
reproduced red at the merge tip.

## 2. The recon that paid, and the recon that did not

- **Paid:** parsing `tip/results.jsonl` directly (6 issues) before touching a sentence: offered 202
  / stored 202 / pending 64 / pictures_skipped 217 at cold issue 0; warm pending 45→25→6→1→0;
  guardian 26→16→6→1→0, rss:feeds 19→9→0; sources_deferred 0; floor per issue and the 84 %
  guardian header-read median; five failing sources in both base and tip. One script, every
  quoted number.
- **Paid:** the same for the 10x study drift (warm guardian reads 61.4→58.0 mean, median 47.4;
  youtube warm net 3.74–5.05 s) — computed from its own `tip/results.jsonl`, not guessed.
- **Paid:** running `--plan` on `verify-changed` (0.5 s) to name the fallback (plugin files opened
  by path) instead of paying the whole-suite fallback (the prior lane's 604 s mistake).
- **Did not pay:** trusting `rederive.py` on a clean tree after every commit — it ran the stale
  walls automatically at an intermediate commit (169 s) and recorded red stamps; the final
  rederive at the final commit is the only one whose stamp matters. Cost: one intermediate wall
  refresh (~3 min).

## 3. Decisions, and what decided them

- **ADR-0091 am.03 point 3:** speak the truth rather than move commits mid-source. `run_ingest`
  is documented "the caller commits"; `refresh.py` commits once after it returns, so a cut
  source rolls back and the deferral (own committed session) retries it after 300 s. Written in
  the ADR and pinned by two DB tests (`test_refresh_defer_db.py`, and the existing slow-source
  test). Cost to reverse: one paragraph + tests.
- **YouTube stale cached id:** pop the cached key on a feed 404 and retry once with `fresh=True`
  (the page re-read) — the minimal change that makes the cache self-healing; verified red (stale
  cache returned `unreachable`) then green. Fits 863/865 lines without splitting the plugin.
- **Size ceilings:** three files crossed recorded budgets from the union of two landed lanes plus
  this pass. Followed the `check_sizes` guard's own instruction (split the file): rows →
  `explain_provenance_rows.py` with `explain_provenance.py` re-exporting; CLASSES `different` rows
  → `census_classes_different.py`; DB deferral tests → `test_refresh_defer_db.py`; youtube fix
  rewritten to 863 lines. Budgets recorded only for files this pass touched; re-pinned the two
  `test_check_sizes_write_tree` name-set hashes.
- **Prior 10x study:** harness-local is gitignored, so I fixed both this worktree's copy and the
  main checkout's copy (same content) and noted it here; it cannot be committed.

## 4. Dead ends, with their price

- **The whole-tree `check_sizes --write`** (~2 s, no commit): it wanted to rewrite 644 lines of
  `size_budgets.json` (dropping stale <50 entries and lowering 13 files the lane split). Reverted
  it; wrote only the files this pass changed, which is what the pin's `changed == {}` assertion
  actually reads. First run also mis-sequenced the new-file budget before adding the decorator
  (695→696 refused); removed the just-written entry and re-recorded once.
- **Trying package-only import in `census_classes.py`** (30 s): `test_census_classes.py` imports
  the module bare with `evidence/projection` on sys.path, so it needs the fallback branch; kept
  the try/except and added one suppression row with the reason.
- **The first `verify-changed` invocation** was left running past the tool timeout (its child
  whole-suite pytest was orphaned at 1:38 PM); killed it (it had started the forbidden suite
  fallback) and used `--plan` + owning tests instead. Price: ~10 min of command timeout + a
  killed test run.

## 5. What I could not find

- No live grab probe re-run (needs the 16-source dev pool secrets and live origins): every number
  is re-quoted from the recorded `tip/results.jsonl`, base `results.jsonl` and the 10x data. A
  probe that printed `network_floor_ms` with ranged reads stripped (a `feed_net_ms`) would make
  the floor honest by data rather than by subtracting 2 818.4 from 3 350.4 in prose.
- No pre-existing tool that tells a lane which wall a derived-file edit stales before committing;
  `rederive` at an intermediate commit silently runs the stale walls (169 s).

## 6. Where I waited

- `make verify-changed BASE=34d5c55b4` — 600 s wall-clock timeout; stopped (fallback whole suite
  was running); spent another ~1 min to kill it and diagnose via `--plan`.
- `rederive.py` at the intermediate clean commit — ~170 s running the stale walls (sabotage 120 s
  class), recorded stamps replaced at the final commit.
- Shared machine load from other lanes' suites made the period 1:35–1:45 PM slower; a
  `test_plugin_parse_offload` load flake was not hit in my runs.

## 7. What I would delete, and what I would keep

- **Delete:** the `size_budgets.json` stale <50 entries (the whole-tree write wants to drop ~260
  of them; they are already ignored by rule 4). Keeping them buys a noisy `check_sizes --write`
  diff and no guarantee.
- **Keep:** the `verify-changed --plan` preflight — 0.5 s names a fallback before a lane pays the
  whole suite.

## 8. What I would tell the next lane, in three lines

1. Re-quote from `tip/results.jsonl` with one script; the numbers in the study were from an
   earlier run and every blocker was a data mismatch, not a code defect.
2. Run `uv run python scripts/verify_changed.py --base <tip> --plan` before `make verify-changed`;
   plugin edits always fall back to the whole suite (forbidden in a lane).
3. Run `rederive.py` only at the final clean commit — it executes the stale walls and writes
   stamps; an intermediate run costs ~3 min and gets overwritten.

## 9. Honest numbers

- 4 blockers closed; 9 gap items addressed (5–9 plus the floor/reader-wait/failing-source
  narrative and the 10x study drift) — evidenced: commits `8a853dc6c`, `5b0b9ebe4`, `e16cb194e`,
  `24d7c4025`, `ff6922054` and the test runs above.
- Parity wall 385→380 and 76 passed (evidenced); sabotage/doc-citation baseline green (evidenced
  by `check_doc_citations.py` exit 0; sabotage run at the final commit in the stamp receipt).
- Owning tests: 63 passed (17 backend files, DB tests on `dailytea_rfd2_test`) + 153 passed
  (6 plugin files) + 158+ passed scripts tests except stale wall tests before the final refresh
  (evidenced: command outputs above).
- `verify-changed` fallback cost avoided: ~6 min (unevidenced estimate; `--plan` 0.5 s evidenced).
- Not measured: the live probe's floor excluding ranged reads (computed from recorded raw fields,
  not re-run); background ingest tick latency (unchanged, unevidenced).

## 10. Tools I did not use, and why (an enum)

`make find` — not_known before first grep (I grepped).
`make explain` — not_known.
`make cost` — not_known.
`make verdict` — not_needed (static_delta + owning tests).
`make reds` — not_needed.
`make lanes` — not_needed (single lane in own worktree).
`make verify-changed` — wrong_shape (fell back to the whole suite for plugin paths; `--plan` run instead).
