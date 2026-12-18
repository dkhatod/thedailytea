# ci-land-suite-headroom-1 — work log

**Wall clock:** 2026-12-18T15:08:16-05:00 → 2026-12-18T16:05:00-05:00   **Commands:** see LOG   **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa (floor) → trial-merge eb3c49056 (874a16656 coverage-gap)   **Tip at end:** (see final commit)   **Files touched:** scripts/land_check.py, scripts/land_rows.py, .github/workflows/verify.yml, docs/harness/LANDING.md, docs/decisions.md, scripts/tests/test_land_check_red.py, harness/tests/test_land_suite_timeout.py, worklog

## LOG

```jsonl
{"t": "2026-12-18T15:08:16-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-land-suite-headroom-1 /tmp/wt-clsh1 origin/land/final5 && git merge --no-ff lane/land-suite-coverage-gap-1", "exit": 0, "why": "lane base: floor 8b4a44baa + trial-merge of reviewed 874a16656 (clean, ort)"}
{"t": null, "stamp": "none", "cmd": "git diff 8b4a44baa..874a16656 -- scripts/land_check.py scripts/land_rows.py", "exit": 0, "why": "recon: coverage-gap already added failed_nodeids(run_id) fallback; red summary still printed observer ingest line"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check_red.py -q", "exit": 1, "why": "red-first: 2 failed — reproduced CI line land-suite: red — no green receipt written (pytest exit 1: observer: 2 receipt(s) folded into the lake) and missing observer native junit fallback"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs.py -q -k land_suite_job_keeps", "exit": 1, "why": "red-first: timeout pin 25 != 35"}
{"t": "2026-12-18T15:19:10-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_check*.py scripts/tests/test_land_suite_*.py harness/tests/test_verify_jobs.py harness/tests/test_land_suite_timeout.py -q", "exit": 0, "why": "owning tests green: 51 passed in 23.1 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 874a16656", "exit": 0, "why": "sizes 0 over after moving red_nodeids/junit_failed to land_rows (land_check 679/700) and timeout pin to own file"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 874a16656", "exit": 0, "why": "static_delta PASS, 0 introduced, 10 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 874a16656", "exit": 0, "why": "seam exit 0: no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "make verify-docs BASE=874a16656", "exit": 1, "why": "seam green; scrub red on 11 pre-existing home paths in docs/worklogs untouched by this lane"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "derived pins updated (concepts, scripts inventory, census, projection quotes); report+stamps skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree)", "exit": 0, "why": "report unchanged; walls-refresh re-read sabotage 287.4 s (66/69, 3 baseline red), parameter-proofs 77.4 s green 17/17, scenarios 10.7 s green 49"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "context-map staleness from docs/worklog edits"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 2, "why": "floor cost: selected 58 of 882 files, 2-worker laptop-shared hit 600 s timeout at 480/785 (NOT MEASURED); retried 4 workers at lane base"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=874a16656 (TDTOBS_PROFILE=laptop-solo)", "exit": 0, "why": "green — 358 passed, 0 failed, 1 skipped; static 37.8 s + tests 406.5 s = 450.0 s, selected 30 of 882"}
```

## 1. Where I started, and why there
Read the brief, HEAD.md, HOWTO-change.md, rot #15, the reviewed coverage-gap branch diff and its review. Created the lane at floor `8b4a44baa`, trial-merged `lane/land-suite-coverage-gap-1` @ `874a16656` cleanly (merge `eb3c49056`) per the update. The brief's premise that the red log named no nodeids was exact: the reviewed branch had already added `failed_nodeids` as a fallback but never tested it and `_summary("parity")` fell back to the observer's last line (the ingest line) when the run id ended in a letter.

## 2. The recon that paid, and the recon that did not
Paid: `git diff 8b4a44baa..874a16656 -- scripts/land_check.py scripts/land_rows.py` (showed `failed_nodeids` already wired, observer junit not read, summary still noisy); `grep -n 'folded into the lake' harness scripts` (found `cli.py:49` prints it to stderr); `check_sizes --changed` (caught two budget breaches before commit). Did not pay: reading the whole `WORKLOG.md` first (needed only the §10 shape) and a first grep for rot #15 by `#15` which missed the table row formatting.

## 3. Decisions, and what decided them
- **Base = trial-merge `874a16656`** (merge commit `eb3c49056`), not floor-only: the reviewed branch edits the same land-suite job, and its land_check already imports `failed_nodeids`; cost to reverse is reverting the merge commit.
- **Filter observer noise in `_summary`** (`OBSERVER_NOISE = ("observer:", "observer warning:")`) and diagnose nodeids from `red_nodeids` → legacy `.cache/land_suite_junit.xml` → `failed_nodeids(run_id)` lake → observer `run_root()/run_id/native/pytest.xml`. Rejected changing the observer's stderr (another owner; the gate should not print upkeep noise as a summary).
- **Move `red_nodeids`/`junit_failed` to `land_rows.py`** rather than raise or squeeze `land_check.py` (was exactly its 700 budget); land_rows already owns the lake red nodeids.
- **Timeout 25 → 35 with dated comment** (owner-approved 18 Dec, rot #15): measured whole suite at floor 8b4a44baa = 718 s scripts (CI 702 s) + 239 s backend/harness fast with DB + 117 s slow ≈ 18 min pytest at 4 workers + ~1–2 min Postgres/migrations/npm ci = 19–23 min; 25 left 4–6 min, 35 leaves ~12–16 min. Did not touch land_check's 900 s cap or any test cap.
- **Pin in `harness/tests/test_land_suite_timeout.py`**: test_verify_jobs.py sits at its 151-line budget; new file has ceiling 700 and owns the YAML timeout pin.
- `docs/harness/LANDING.md` + `docs/decisions.md`: dated raise and the reviewer's floor caveat sentence (18 fast + 18 slow reds, owner fresh-clone-reds).

## 4. Dead ends, with their price
- First red test used run id ending in digits (`...abcdef1234`), so `_summary("parity")` matched the observer run line's trailing `1234 failed` and the test passed before the fix (~2 min). Fixed by ending the run id in a hex letter like real run ids; then the test reproduced the CI ingest line exactly.
- Appended the timeout pin to `test_verify_jobs.py` (151-line budget → 152, red) and put helpers inline in `land_check.py` (700 budget → 713, red); fixed by moving both to their proper owners rather than raising ceilings (~4 min).

## 5. What I could not find
No real GitHub Actions land-suite run at the new 35-minute timeout exists yet (push-only on land/**); the headroom is projected from measured local and CI-702 s numbers. A tool that printed observed CI job wall time for the first land push would close that loop.

## 6. Where I waited
No waits ≥ 30 s; the bounded pytest runs took 23.1 s; `verify-changed` refused immediately on stale wall stamps before the rederive pass.

## 7. What I would delete, and what I would keep
Delete `_summary("parity")` as a fallback to the last line — a summary that can be log upkeep noise is worse than "no output". Keep the `red:` nodeid lines: they are the one thing a CI reader needs.

## 8. What I would tell the next lane, in three lines
The observer's stderr ingest line is the last line of `stdout+stderr` when the run id ends in a letter — test with a letter-ending run id or you will pass before the fix. `land_check.py` has 21 lines of budget left; put red-reading helpers in `land_rows.py`. `test_verify_jobs.py` is at its 151-line budget; new workflow pins go in a new/other test file.

## 9. Honest numbers
- Timeout justification (measured, evidenced in coverage-gap worklog at floor 8b4a44baa): scripts/tests 718 s local / 702 s CI, backend/harness fast 239 s with DB, slow 117 s → ~18 min pytest + ~1–2 min setup = 19–23 min; 35 min leaves ~12–16 min.
- Owning tests: 51 passed in 23.1 s (9 files, includes new `test_land_suite_timeout.py`) — evidenced.
- sizes --changed --base 874a16656: 0 over budget, 0 over ceiling (4 changed files of ours; land_check 679/700) — evidenced.
- static_delta --base 874a16656: PASS, 0 introduced, 10 pre-existing — evidenced.
- seam check: exit 0, no seam touches detected — evidenced.
- verify-changed BASE=874a16656 (TDTOBS_PROFILE=laptop-solo, 4 workers): green — 358 passed, 0 failed, 1 skipped; static 37.8 s + tests 406.5 s = 450.0 s; selected 30 of 882 test files (2 changed test files run themselves) — evidenced.
- verify-changed BASE=8b4a44baa (floor): NOT MEASURED twice — at default 2-worker laptop-shared the 58-file selection hit the 600 s tests cap at 480/785; note the floor selection includes the unlanded coverage-gap lane's 29 files, which is why the lane uses its true base 874a16656 for the scoped proof.
- rederive at FINAL worklog tree: derived pins green; walls refresh sabotage 287.4 s red 66/69 (3 baseline red, tree unchanged), parameter-proofs 77.4 s green 17/17, scenarios 10.7 s green 49; audit total 391.5 s measured — evidenced.
- verify-docs scrub: 11 pre-existing home-path findings in docs/worklogs untouched by this lane — evidenced.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_known (grepped files directly)
- `make explain` — not_used (read the land-suite job and rot #15 directly)
- `make cost` — not_run (no budget cap changed beyond the owner-approved timeout; measurements were already at floor)
- `make verdict` — not_used (lane does not merge; checks are scoped to its diff)
- `make lanes` — not_used (own worktree; no contested file beyond the trial-merge handled by git)
